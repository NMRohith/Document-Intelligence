"""Tests for sign-in: only valid tokens are accepted, and users can't reach each other's files.

Real Firebase tokens are signed with Google's private key. Here we sign them with our own key
and tell the app to trust it, so the real checking code runs without any network.
"""

import json
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from fastapi.testclient import TestClient
from google.auth import crypt, jwt
from google.auth.exceptions import TransportError
from google.oauth2 import id_token

from app import config
from app.main import app
from app.services import answering, embeddings, vector_store
from tests.test_documents import make_pdf

PROJECT = "test-project"
client = TestClient(app)


def make_key() -> tuple[crypt.RSASigner, str]:
    """Create a private key for signing and the matching public certificate."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "test")])
    now = datetime.now(UTC)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(1)
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=1))
        .sign(key, hashes.SHA256())
    )
    private_pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption(),
    ).decode()
    public_pem = certificate.public_bytes(serialization.Encoding.PEM).decode()
    return crypt.RSASigner.from_string(private_pem, key_id="key-1"), public_pem


SIGNER, CERTIFICATE = make_key()
OTHER_SIGNER, _ = make_key()


def make_token(user_id: str = "alice", project: str = PROJECT, age: int = 0, signer=SIGNER, **extra) -> str:
    issued = int(time.time()) - age
    details = {
        "sub": user_id,
        "aud": project,
        "iss": f"https://securetoken.google.com/{project}",
        "iat": issued,
        "exp": issued + 3600,
        **extra,
    }
    return jwt.encode(signer, details).decode()


def sign_in(user_id: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(user_id)}"}


@pytest.fixture(autouse=True)
def setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(app, "dependency_overrides", {})  # use the real sign-in check
    monkeypatch.setattr(config, "UPLOAD_DIR", tmp_path)
    monkeypatch.setattr(config, "USERS_DB", tmp_path / "users.db")
    monkeypatch.setattr(config, "FIREBASE_PROJECT_ID", PROJECT)
    monkeypatch.setattr(id_token, "_fetch_certs", lambda request, url: {"key-1": CERTIFICATE})


def test_every_endpoint_except_health_needs_sign_in() -> None:
    checked = 0
    for path, methods in client.get("/openapi.json").json()["paths"].items():
        if path == "/api/health":
            continue
        for method in methods:
            url = path.replace("{document_id}", "0" * 32).replace("{number}", "0")
            assert client.request(method, url).status_code == 401, f"{method} {path}"
            checked += 1
    assert checked >= 6


@pytest.mark.parametrize(
    "token",
    [
        "not-a-token",
        make_token(age=7200),  # expired an hour ago
        make_token(project="another-app"),  # made for a different app
        make_token(signer=OTHER_SIGNER),  # not signed by Google
        make_token(user_id="../bob"),  # would point at another folder
    ],
)
def test_rejects_bad_tokens(token: str) -> None:
    response = client.get("/api/documents", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401


def test_rejects_a_token_changed_after_signing() -> None:
    header, payload, signature = make_token("alice").split(".")
    other_payload = make_token("bob").split(".")[1]
    assert payload != other_payload
    response = client.get(
        "/api/documents", headers={"Authorization": f"Bearer {header}.{other_payload}.{signature}"}
    )
    assert response.status_code == 401


def test_clear_error_when_google_cannot_be_reached(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(request, url) -> None:
        raise TransportError("no internet")

    monkeypatch.setattr(id_token, "_fetch_certs", fail)
    assert client.get("/api/documents", headers=sign_in("alice")).status_code == 503


def test_nothing_works_until_sign_in_is_set_up(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "FIREBASE_PROJECT_ID", "")
    assert client.get("/api/documents", headers=sign_in("alice")).status_code == 503


def test_users_only_reach_their_own_documents(monkeypatch: pytest.MonkeyPatch) -> None:
    namespaces: list[str] = []

    class FakeIndex:
        def upsert(self, vectors, namespace) -> None:
            namespaces.append(namespace)

        def query(self, namespace, **options):
            namespaces.append(namespace)
            return type("Result", (), {"matches": []})

    monkeypatch.setattr(vector_store, "get_index", FakeIndex)
    monkeypatch.setattr(embeddings, "embed_chunks", lambda texts: [[1.0] for _ in texts])
    monkeypatch.setattr(embeddings, "embed_question", lambda question: [1.0])
    alice, bob = sign_in("alice"), sign_in("bob")

    files = {"file": ("secret.pdf", make_pdf("Alice's secret"), "application/pdf")}
    document = client.post("/api/documents/upload", files=files, headers=alice).json()
    url = f"/api/documents/{document['id']}"

    assert [doc["id"] for doc in client.get("/api/documents", headers=alice).json()] == [
        document["id"]
    ]
    # Even knowing the document's ID, Bob gets nothing.
    assert client.get("/api/documents", headers=bob).json() == []
    assert client.get(f"{url}/chunks", headers=bob).status_code == 404
    assert client.post(f"{url}/index", headers=bob).status_code == 404
    assert client.delete(url, headers=bob).status_code == 404
    assert client.get(f"{url}/chunks", headers=alice).status_code == 200

    profile = {"name": "Bob", "birth_date": "1990-05-01", "profession": "Chef"}
    assert client.put("/api/me", json=profile, headers=bob).status_code == 200

    # Bob's question searches only Bob's part of Pinecone.
    answer = client.post("/api/chat", json={"question": "What is the secret?"}, headers=bob)
    assert answer.json()["answer"] == answering.NOT_FOUND_MESSAGE
    assert namespaces == ["user-alice", "user-bob"]
    assert "secret" not in json.dumps(answer.json()["chunks"])
