"""Tests for the question-answering rules. Gemini and Pinecone are replaced with fakes."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from google.genai.errors import ClientError, ServerError

from app.auth import get_user_id
from app import config
from app.main import app
from app.schemas import Profile, RetrievedChunk
from app.services import answering, embeddings, users, vector_store
from app.services.answering import NOT_FOUND_MESSAGE, NOT_FOUND_REPLY, find_citations

client = TestClient(app)


@pytest.fixture(autouse=True)
def signed_in(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "USERS_DB", tmp_path / "users.db")
    profile = Profile(name="Alice", birth_date="1990-05-01", profession="Baker")
    users.save_profile("alice", "alice@example.com", "password", profile)
    monkeypatch.setattr(app, "dependency_overrides", {get_user_id: lambda: "alice"})


def make_chunk(number: int, relevant: bool) -> RetrievedChunk:
    return RetrievedChunk(
        number=number,
        document_id="d" * 32,
        filename="handbook.pdf",
        page=number,
        chunk_index=number,
        text=f"text {number}",
        score=0.8 if relevant else 0.3,
        relevant=relevant,
    )


@pytest.fixture
def ask(monkeypatch: pytest.MonkeyPatch):
    """Ask a question with a given search result and Gemini reply.

    Returns the API's response and the chunks that were sent to Gemini.
    """

    def run(chunks: list[RetrievedChunk], reply: str | None = None):
        sent: list[RetrievedChunk] = []

        def fake_gemini(question: str, relevant: list[RetrievedChunk]) -> str:
            assert reply is not None, "Gemini should not have been called"
            sent.extend(relevant)
            return reply

        monkeypatch.setattr(embeddings, "embed_question", lambda question: [1.0])
        monkeypatch.setattr(vector_store, "search", lambda user_id, vector: chunks)
        monkeypatch.setattr(answering, "ask_gemini", fake_gemini)
        return client.post("/api/chat", json={"question": "How?"}).json(), sent

    return run


def test_answer_marks_only_the_cited_chunks(ask) -> None:
    chunks = [make_chunk(1, True), make_chunk(2, True), make_chunk(3, False)]

    body, sent = ask(chunks, "Like this [2].")

    assert body["found"] is True
    assert body["answer"] == "Like this [2]."
    assert [chunk["cited"] for chunk in body["chunks"]] == [False, True, False]
    assert [chunk.number for chunk in sent] == [1, 2]  # weak chunk 3 was held back


def test_refuses_without_calling_gemini_when_nothing_is_relevant(ask) -> None:
    body, _ = ask([make_chunk(1, False)])

    assert body["found"] is False
    assert body["answer"] == NOT_FOUND_MESSAGE
    assert len(body["chunks"]) == 1  # still shown, so the user can see what was searched


def test_refuses_when_no_documents_are_indexed(ask) -> None:
    body, _ = ask([])

    assert (body["found"], body["answer"]) == (False, NOT_FOUND_MESSAGE)


@pytest.mark.parametrize(
    "reply",
    [
        NOT_FOUND_REPLY,
        f"{NOT_FOUND_REPLY}. Source [1] is about something else.",
        "Trust me.",  # no citation
        "See [9].",  # source 9 doesn't exist
    ],
)
def test_refuses_answers_that_are_not_backed_by_a_source(ask, reply: str) -> None:
    body, _ = ask([make_chunk(1, True)], reply)

    assert (body["found"], body["answer"]) == (False, NOT_FOUND_MESSAGE)
    assert body["chunks"][0]["cited"] is False


def test_find_citations() -> None:
    assert find_citations("Yes [1], not always [2, 3]. In [2024a] no.") == {1, 2, 3}


@pytest.mark.parametrize("question", ["", "   ", "x" * 1001])
def test_rejects_bad_questions(question: str) -> None:
    assert client.post("/api/chat", json={"question": question}).status_code == 422


@pytest.mark.parametrize(
    ("error", "status_code", "message"),
    [
        (ServerError(503, {"error": {"message": "secret detail"}}), 503, "Gemini is busy"),
        (ConnectionError("secret detail"), 502, "Could not get an answer"),
        (ClientError(429, {"error": {"message": "secret detail, PerMinute"}}), 429, "wait a minute"),
        (ClientError(429, {"error": {"message": "secret detail, PerDay"}}), 429, "try again tomorrow"),
    ],
)
def test_failures_give_a_clear_error(
    monkeypatch: pytest.MonkeyPatch, error: Exception, status_code: int, message: str
) -> None:
    def fail(question: str) -> None:
        raise error

    monkeypatch.setattr(embeddings, "embed_question", fail)

    response = client.post("/api/chat", json={"question": "Hi?"})

    assert response.status_code == status_code
    assert message in response.json()["detail"]
    assert "secret detail" not in response.text
