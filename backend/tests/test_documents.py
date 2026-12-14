import io
from datetime import UTC, datetime
from pathlib import Path

import docx
import pymupdf
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app import config
from app.auth import get_user_id
from app.main import add_website, app
from app.routers import documents
from app.schemas import DocumentInfo
from app.services import embeddings, storage, users, vector_store

client = TestClient(app)


def make_pdf(*pages: str, password: str | None = None) -> bytes:
    """Build a real PDF in memory with one page per text."""
    with pymupdf.open() as pdf:
        for text in pages:
            page = pdf.new_page()
            if text:
                page.insert_text((72, 72), text)
        if password:
            return pdf.tobytes(
                encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw=password, owner_pw=password
            )
        return pdf.tobytes()


def make_docx() -> bytes:
    """Build a real Word document with a paragraph, a table, and another paragraph."""
    document = docx.Document()
    document.add_paragraph("Sales report")
    table = document.add_table(rows=3, cols=2)
    for row, values in zip(table.rows, [("Region", "Sales"), ("North", "120"), ("South", "95")]):
        for cell, value in zip(row.cells, values):
            cell.text = value
    document.add_paragraph("End of report")
    file = io.BytesIO()
    document.save(file)
    return file.getvalue()


@pytest.fixture(autouse=True)
def temp_upload_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Sign in as "alice" and use a temporary folder instead of backend/uploads."""
    monkeypatch.setattr(app, "dependency_overrides", {get_user_id: lambda: "alice"})
    monkeypatch.setattr(config, "UPLOAD_DIR", tmp_path)
    monkeypatch.setattr(config, "USERS_DB", tmp_path / "users.db")
    alice_folder = tmp_path / "alice"
    alice_folder.mkdir()
    return alice_folder


@pytest.fixture(autouse=True)
def saved_vectors(monkeypatch: pytest.MonkeyPatch) -> dict[str, list[float]]:
    """Replace Gemini and Pinecone with fakes: tests never use the network or your quota."""
    saved: dict[str, list[float]] = {}

    def fake_save(user_id, doc, chunks, vectors) -> None:
        for chunk, vector in zip(chunks, vectors, strict=True):
            saved[f"{doc.id}#{chunk.index}"] = vector

    monkeypatch.setattr(embeddings, "embed_chunks", lambda texts: [[1.0] for _ in texts])
    def fake_delete(user_id, doc) -> None:
        for index in range(doc.chunk_count):
            saved.pop(f"{doc.id}#{index}", None)

    monkeypatch.setattr(vector_store, "save_chunks", fake_save)
    monkeypatch.setattr(vector_store, "delete_chunks", fake_delete)
    return saved


def upload(filename: str, content: bytes):
    return client.post(
        "/api/documents/upload",
        files={"file": (filename, content, "application/pdf")},
    )


def test_health() -> None:
    assert client.get("/api/health").json() == {"status": "ok"}


def test_upload_saves_pdf_and_chunks_with_page_numbers(temp_upload_dir: Path) -> None:
    pdf = make_pdf("Cats are mammals.", "Parrots are birds.")

    response = upload("animals.pdf", pdf)

    assert response.status_code == 201
    body = response.json()
    assert body["filename"] == "animals.pdf"
    assert body["size_bytes"] == len(pdf)
    assert (body["page_count"], body["chunk_count"]) == (2, 2)
    assert (temp_upload_dir / f"{body['id']}.pdf").read_bytes() == pdf

    chunks = client.get(f"/api/documents/{body['id']}/chunks").json()
    assert chunks == [
        {"index": 0, "page": 1, "text": "Cats are mammals.", "image": None},
        {"index": 1, "page": 2, "text": "Parrots are birds.", "image": None},
    ]


def test_upload_indexes_every_chunk(saved_vectors: dict[str, list[float]]) -> None:
    body = upload("animals.pdf", make_pdf("Cats", "Parrots")).json()

    assert body["indexed"] is True
    assert set(saved_vectors) == {f"{body['id']}#0", f"{body['id']}#1"}


def test_document_is_kept_when_indexing_fails_and_can_be_retried(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(texts: list[str]) -> None:
        raise ConnectionError("no internet")

    with monkeypatch.context() as broken:
        broken.setattr(embeddings, "embed_chunks", fail)
        response = upload("animals.pdf", make_pdf("Cats"))
        document_id = response.json()["id"]
        assert response.status_code == 201
        assert response.json()["indexed"] is False
        assert client.post(f"/api/documents/{document_id}/index").status_code == 502

    assert client.post(f"/api/documents/{document_id}/index").json()["indexed"] is True
    assert client.get("/api/documents").json()[0]["indexed"] is True


def test_delete_removes_files_and_only_its_own_vectors(
    temp_upload_dir: Path, saved_vectors: dict[str, list[float]]
) -> None:
    deleted_id = upload("delete-me.pdf", make_pdf("Cats", "Dogs")).json()["id"]
    kept_id = upload("keep-me.pdf", make_pdf("Birds")).json()["id"]

    response = client.delete(f"/api/documents/{deleted_id}")

    assert response.status_code == 204
    assert set(saved_vectors) == {f"{kept_id}#0"}
    assert list(temp_upload_dir.glob(f"{deleted_id}*")) == []
    assert [doc["id"] for doc in client.get("/api/documents").json()] == [kept_id]
    assert client.delete(f"/api/documents/{deleted_id}").status_code == 404


def test_nothing_is_deleted_when_pinecone_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    document_id = upload("animals.pdf", make_pdf("Cats")).json()["id"]

    def fail(user_id, doc) -> None:
        raise ConnectionError("no internet")

    monkeypatch.setattr(vector_store, "delete_chunks", fail)

    assert client.delete(f"/api/documents/{document_id}").status_code == 502
    assert len(client.get("/api/documents").json()) == 1
    assert client.get(f"/api/documents/{document_id}/chunks").status_code == 200


def test_index_unknown_document() -> None:
    assert client.post(f"/api/documents/{'0' * 32}/index").status_code == 404


def test_list_is_empty_at_first() -> None:
    assert client.get("/api/documents").json() == []


def test_list_returns_newest_first(temp_upload_dir: Path) -> None:
    for day, name in [(1, "old.pdf"), (3, "newest.pdf"), (2, "middle.pdf")]:
        info = DocumentInfo(
            id=str(day) * 32,
            filename=name,
            size_bytes=1,
            uploaded_at=datetime(2026, 1, day, tzinfo=UTC),
        )
        storage.save_document(info, [], temp_upload_dir)

    names = [doc["filename"] for doc in client.get("/api/documents").json()]

    assert names == ["newest.pdf", "middle.pdf", "old.pdf"]


def test_chunks_of_unknown_document() -> None:
    assert client.get(f"/api/documents/{'0' * 32}/chunks").status_code == 404
    assert client.get("/api/documents/not-an-id/chunks").status_code == 422


@pytest.mark.parametrize(
    ("filename", "content", "message"),
    [
        ("photo.png", b"hello", "Only PDF, Word"),
        ("fake.pdf", b"this is not really a pdf", "not a valid .pdf"),
        ("fake.docx", b"this is not really a docx", "not a valid .docx"),
        ("broken.docx", b"PK\x03\x04garbage", "damaged"),
        ("program.txt", b"MZ\x00\x01\x02", "does not contain readable text"),
        ("empty.txt", b"", "No text found"),
        ("broken.pdf", b"%PDF-1.4\ngarbage", "damaged"),
        ("scan.pdf", make_pdf(""), "No text found"),
        ("secret.pdf", make_pdf("hidden", password="pw"), "password-protected"),
    ],
)
def test_rejected_uploads_leave_no_files(
    temp_upload_dir: Path, filename: str, content: bytes, message: str
) -> None:
    response = upload(filename, content)

    assert response.status_code == 400
    assert message in response.json()["detail"]
    assert list(temp_upload_dir.iterdir()) == []


def test_word_and_text_files_are_saved_and_deleted(temp_upload_dir: Path) -> None:
    for filename, content in [("CV.DOCX", make_docx()), ("notes.md", b"# Cats\nThey purr.")]:
        document = upload(filename, content).json()
        assert document["indexed"] is True
        suffix = Path(filename).suffix.lower()
        assert (temp_upload_dir / f"{document['id']}{suffix}").read_bytes() == content
        assert client.delete(f"/api/documents/{document['id']}").status_code == 204
    assert list(temp_upload_dir.iterdir()) == []


def test_rejects_documents_with_too_much_text(
    temp_upload_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "MAX_CHUNKS", 2)

    response = upload("long.txt", b"many words " * 1000)

    assert response.status_code == 400
    assert "too much text" in response.json()["detail"]
    assert list(temp_upload_dir.iterdir()) == []


def test_rejects_too_large_file(
    temp_upload_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "MAX_UPLOAD_SIZE_BYTES", 10)

    response = upload("big.pdf", make_pdf("hello"))

    assert response.status_code == 413
    assert list(temp_upload_dir.iterdir()) == []  # partial file was cleaned up


def test_limits_how_many_documents_a_user_keeps(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "MAX_DOCUMENTS", 1)
    document_id = upload("one.txt", b"Cats").json()["id"]

    response = upload("two.txt", b"Dogs")
    assert response.status_code == 409
    assert "up to 1 documents" in response.json()["detail"]

    client.delete(f"/api/documents/{document_id}")
    assert upload("two.txt", b"Dogs").status_code == 201


def test_daily_upload_limit_counts_deleted_documents(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "DAILY_UPLOAD_LIMIT", 2)
    for _ in range(2):
        document_id = upload("cats.txt", b"Cats").json()["id"]
        client.delete(f"/api/documents/{document_id}")
    assert upload("cats.txt", b"Cats").status_code == 429

    monkeypatch.setitem(app.dependency_overrides, get_user_id, lambda: "bob")
    assert upload("cats.txt", b"Cats").status_code == 201  # other users are not affected

    monkeypatch.setitem(app.dependency_overrides, get_user_id, lambda: "alice")
    monkeypatch.setattr(users, "today", lambda: "2999-01-01")  # the next day
    assert upload("cats.txt", b"Cats").status_code == 201


def test_a_searchable_document_is_not_indexed_again(monkeypatch: pytest.MonkeyPatch) -> None:
    document_id = upload("cats.txt", b"Cats").json()["id"]

    def fail(texts: list[str]) -> None:
        raise AssertionError("Gemini should not have been called")

    monkeypatch.setattr(embeddings, "embed_chunks", fail)
    assert client.post(f"/api/documents/{document_id}/index").json()["indexed"] is True


def test_serves_the_website_next_to_the_api(tmp_path: Path) -> None:
    website = tmp_path / "dist"
    (website / "assets").mkdir(parents=True)
    (website / "index.html").write_text("<h1>The website</h1>")
    (website / "assets" / "app.js").write_text("let a = 1")
    (tmp_path / "secret.txt").write_text("secret")
    one_app = FastAPI()
    one_app.include_router(documents.router)
    add_website(one_app, website)
    visitor = TestClient(one_app)

    for path in ["/", "/chat", "/documents"]:
        assert "The website" in visitor.get(path).text
    assert visitor.get("/assets/app.js").text == "let a = 1"
    assert visitor.get("/assets/missing.js").status_code == 404
    assert visitor.get("/api/unknown").status_code == 404
    for path in ["/%2e%2e/secret.txt", "/assets/%2e%2e/%2e%2e/secret.txt"]:
        assert "secret" not in visitor.get(path).text


def test_strips_folders_from_filename() -> None:
    response = upload("../../secret/evil.pdf", make_pdf("hello"))

    assert response.status_code == 201
    assert response.json()["filename"] == "evil.pdf"
