"""Accounts for a publishing house: admin bootstrap, closed registration,
roles, deactivation and lockout after repeated failures."""
import json

import pytest
from fastapi.testclient import TestClient

import app.api as api_module
from security import auth as auth_module
from security.auth import AuthService

PASSWORD = "sufficiently-long-password"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(api_module, "PROJECT_ROOT", tmp_path)
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setenv("JWT_SECRET", "test-secret-key-which-is-long-enough-123")
    monkeypatch.delenv("AUTH_OPEN_REGISTRATION", raising=False)
    auth_module._failures.clear()
    yield TestClient(api_module.api)
    auth_module._failures.clear()


def _token(client, user, password=PASSWORD):
    response = client.post("/api/auth/login", json={"username": user, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_first_account_is_admin_and_registration_then_closes(client):
    assert client.get("/api/health").json()["registration_open"] is True
    first = client.post("/api/auth/register", json={"username": "editrice", "password": PASSWORD})
    assert first.json() == {"created": True, "role": "admin"}

    assert client.get("/api/health").json()["registration_open"] is False
    refused = client.post("/api/auth/register", json={"username": "intrus", "password": PASSWORD})
    assert refused.status_code == 403

    admin = _token(client, "editrice")
    assert client.get("/api/auth/me", headers=admin).json()["role"] == "admin"
    created = client.post("/api/admin/users", headers=admin,
                          json={"username": "lecteur", "password": PASSWORD})
    assert created.json()["role"] == "user"
    reader = _token(client, "lecteur")
    assert client.get("/api/auth/me", headers=reader).json()["role"] == "user"
    assert client.get("/api/admin/users", headers=reader).status_code == 403
    assert client.post("/api/admin/users", headers=reader,
                       json={"username": "autre", "password": PASSWORD}).status_code == 403


def test_open_registration_can_be_enabled(client, monkeypatch):
    client.post("/api/auth/register", json={"username": "editrice", "password": PASSWORD})
    monkeypatch.setenv("AUTH_OPEN_REGISTRATION", "true")
    response = client.post("/api/auth/register", json={"username": "lecteur", "password": PASSWORD})
    assert response.json() == {"created": True, "role": "user"}


def test_deactivation_ends_existing_sessions(client):
    client.post("/api/auth/register", json={"username": "editrice", "password": PASSWORD})
    admin = _token(client, "editrice")
    client.post("/api/admin/users", headers=admin, json={"username": "lecteur", "password": PASSWORD})
    reader = _token(client, "lecteur")
    assert client.get("/api/auth/me", headers=reader).status_code == 200

    assert client.patch("/api/admin/users/lecteur", headers=admin, json={"disabled": True}).status_code == 200
    assert client.get("/api/auth/me", headers=reader).status_code == 401
    assert client.post("/api/auth/login", json={"username": "lecteur", "password": PASSWORD}).status_code == 403

    client.patch("/api/admin/users/lecteur", headers=admin, json={"disabled": False})
    assert _token(client, "lecteur")


def test_role_change_applies_to_current_session(client):
    client.post("/api/auth/register", json={"username": "editrice", "password": PASSWORD})
    admin = _token(client, "editrice")
    client.post("/api/admin/users", headers=admin, json={"username": "lecteur", "password": PASSWORD})
    reader = _token(client, "lecteur")
    client.patch("/api/admin/users/lecteur", headers=admin, json={"role": "admin"})
    assert client.get("/api/admin/users", headers=reader).status_code == 200


def test_last_admin_cannot_be_removed_or_disable_itself(client):
    client.post("/api/auth/register", json={"username": "editrice", "password": PASSWORD})
    admin = _token(client, "editrice")
    assert client.patch("/api/admin/users/editrice", headers=admin, json={"role": "user"}).status_code == 400
    assert client.patch("/api/admin/users/editrice", headers=admin, json={"disabled": True}).status_code == 400
    assert client.patch("/api/admin/users/absent", headers=admin, json={"disabled": True}).status_code == 404


def test_password_reset_by_admin(client):
    client.post("/api/auth/register", json={"username": "editrice", "password": PASSWORD})
    admin = _token(client, "editrice")
    client.post("/api/admin/users", headers=admin, json={"username": "lecteur", "password": PASSWORD})
    client.patch("/api/admin/users/lecteur", headers=admin, json={"password": "a-brand-new-password"})
    assert client.post("/api/auth/login", json={"username": "lecteur", "password": PASSWORD}).status_code == 401
    assert _token(client, "lecteur", "a-brand-new-password")


def test_repeated_failures_lock_the_account(client):
    client.post("/api/auth/register", json={"username": "editrice", "password": PASSWORD})
    for _ in range(auth_module.MAX_FAILURES):
        assert client.post("/api/auth/login", json={"username": "editrice", "password": "wrong-password!"}).status_code == 401
    locked = client.post("/api/auth/login", json={"username": "editrice", "password": PASSWORD})
    assert locked.status_code == 429
    assert "bloqué" in locked.json()["detail"]


def test_only_admin_or_owner_archives_a_book(client, tmp_path, monkeypatch):
    client.post("/api/auth/register", json={"username": "editrice", "password": PASSWORD})
    admin = _token(client, "editrice")
    for user in ("lecteur", "deposant"):
        client.post("/api/admin/users", headers=admin, json={"username": user, "password": PASSWORD})
    (tmp_path / "data/library").mkdir(parents=True, exist_ok=True)
    (tmp_path / "data/library/access_policy.json").write_text(json.dumps(
        {"books": {"manuscrit": {"visibility": "private", "owner": "deposant", "users": ["lecteur"]}}}))
    assert not api_module._may_manage_book("lecteur", "manuscrit")
    assert not api_module._may_manage_book("lecteur", "classique_partage")
    assert api_module._may_manage_book("deposant", "manuscrit")
    assert api_module._may_manage_book("editrice", "classique_partage")
    reader = _token(client, "lecteur")
    assert client.post("/api/library/reindex/manuscrit", headers=reader).status_code == 403


def test_service_keeps_roles_in_the_store(tmp_path):
    service = AuthService(tmp_path / "users.json", "secret-" * 6)
    assert service.register("premier", PASSWORD) == "admin"
    assert service.register("second", PASSWORD) == "user"
    assert service.register("tiers", PASSWORD, role="admin") == "admin"
    assert [u["role"] for u in service.list_users()] == ["admin", "user", "admin"]
    with pytest.raises(ValueError):
        service.register("quatre", PASSWORD, role="superuser")
