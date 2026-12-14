"""Tests for profiles, the owner's list of users, and the daily question limit."""

from datetime import date

import pytest

from app import config
from app.schemas import ChatResponse
from app.services import answering, users
from tests.test_auth import client, make_token, setup  # noqa: F401  (setup is a fixture)

OWNER = "owner@example.com"
PROFILE = {"name": "Mira Solberg", "birth_date": "1995-06-15", "profession": "Teacher"}


def sign_in(user_id: str, email: str, verified: bool = True) -> dict[str, str]:
    token = make_token(user_id, email=email, email_verified=verified)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(autouse=True)
def owner(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "OWNER_EMAIL", OWNER)


@pytest.mark.parametrize(
    ("birth_date", "day", "age"),
    [
        (date(2000, 6, 15), date(2026, 6, 14), 25),  # the day before the birthday
        (date(2000, 6, 15), date(2026, 6, 15), 26),
        (date(2004, 2, 29), date(2026, 2, 28), 21),  # born on a leap day
        (date(2004, 2, 29), date(2026, 3, 1), 22),
    ],
)
def test_age(birth_date: date, day: date, age: int) -> None:
    assert users.age_on(birth_date, day) == age


def test_profile_is_empty_at_first_then_saved_and_changed() -> None:
    mira = sign_in("mira", "mira@example.com")
    assert client.get("/api/me", headers=mira).json()["profile"] is None

    assert client.put("/api/me", json=PROFILE, headers=mira).json()["profile"] == PROFILE
    changed = {**PROFILE, "profession": "Head teacher"}
    client.put("/api/me", json=changed, headers=mira)

    assert client.get("/api/me", headers=mira).json()["profile"] == changed


@pytest.mark.parametrize(
    ("change", "status_code"),
    [
        ({"name": "   "}, 422),
        ({"profession": "x" * 81}, 422),
        ({"birth_date": "not a date"}, 422),
        ({"birth_date": "2999-01-01"}, 400),  # in the future
        ({"birth_date": str(date.today().year - 17) + "-01-01"}, 400),  # too young
        ({"birth_date": "1800-01-01"}, 400),
    ],
)
def test_rejects_bad_profiles(change: dict[str, str], status_code: int) -> None:
    mira = sign_in("mira", "mira@example.com")
    response = client.put("/api/me", json={**PROFILE, **change}, headers=mira)
    assert response.status_code == status_code
    assert client.get("/api/me", headers=mira).json()["profile"] is None


def test_owner_sees_everyone_with_age_but_not_date_of_birth() -> None:
    client.put("/api/me", json=PROFILE, headers=sign_in("mira", "mira@example.com"))

    response = client.get("/api/users", headers=sign_in("boss", "Owner@Example.com"))

    [person] = response.json()
    assert (person["name"], person["profession"]) == ("Mira Solberg", "Teacher")
    assert person["age"] == users.age_on(date(1995, 6, 15), date.today())
    assert "1995" not in response.text


@pytest.mark.parametrize(
    ("email", "verified"),
    [("mira@example.com", True), (OWNER, False), ("", True)],  # unverified: could be anyone
)
def test_nobody_else_sees_the_users(email: str, verified: bool) -> None:
    headers = sign_in("mira", email, verified)
    assert client.get("/api/users", headers=headers).status_code == 403
    assert client.get("/api/me", headers=headers).json()["is_owner"] is False


def test_nobody_is_owner_when_it_is_not_set(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "OWNER_EMAIL", "")
    assert client.get("/api/users", headers=sign_in("mira", "")).status_code == 403


def test_daily_question_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "DAILY_QUESTION_LIMIT", 2)
    reply = ChatResponse(answer="Hi", found=True, chunks=[])
    monkeypatch.setattr(answering, "answer_question", lambda user_id, question: reply)
    mira = sign_in("mira", "mira@example.com")

    def ask() -> int:
        return client.post("/api/chat", json={"question": "Hi?"}, headers=mira).status_code

    assert ask() == 403  # no profile yet
    client.put("/api/me", json=PROFILE, headers=mira)
    assert [ask(), ask(), ask()] == [200, 200, 429]
    assert client.get("/api/me", headers=mira).json()["questions_left"] == 0

    monkeypatch.setattr(users, "today", lambda: "2999-01-01")  # the next day
    assert ask() == 200
    user = users.get_user("mira")
    assert (user["questions_total"], users.questions_today(user)) == (3, 1)


def test_failed_questions_do_not_count(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(user_id: str, question: str) -> None:
        raise ConnectionError("no internet")

    monkeypatch.setattr(answering, "answer_question", fail)
    mira = sign_in("mira", "mira@example.com")
    client.put("/api/me", json=PROFILE, headers=mira)

    assert client.post("/api/chat", json={"question": "Hi?"}, headers=mira).status_code == 502
    assert users.get_user("mira")["questions_total"] == 0
