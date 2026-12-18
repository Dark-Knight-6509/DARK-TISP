"""MFA is required for every account and cannot be skipped."""
import pyotp
import pytest
from fastapi.testclient import TestClient

from dark_tisp import cli
from dark_tisp.config import settings
from dark_tisp.database import SessionLocal, init_db
from dark_tisp.main import app
from dark_tisp.models import AuditLog, Role, User
from dark_tisp.security import auth

PW = "Correct-Horse-9-Battery"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(settings, "require_mfa", True)
    init_db()
    with SessionLocal() as db:
        db.query(AuditLog).delete()
        db.query(User).filter(User.username.like("mfa_%")).delete()
        for name, role in (("mfa_user", Role.VIEWER), ("mfa_admin", Role.ADMIN)):
            db.add(User(username=name, email=f"{name}@example.org", role=role,
                        hashed_password=auth.hash_password(PW), org_id="T"))
        db.commit()
    with TestClient(app) as c:
        yield c
    with SessionLocal() as db:
        db.query(AuditLog).delete()
        db.query(User).filter(User.username.like("mfa_%")).delete()
        db.commit()


def login(c, user, code=None):
    return c.post("/auth/login", json={"username": user, "password": PW, "mfa_code": code})


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def enrol(c, user):
    setup = login(c, user).json()["setup_token"]
    secret = c.post("/auth/mfa/setup", headers=bearer(setup)).json()["secret"]
    r = c.post("/auth/mfa/enable", headers=bearer(setup), json={"code": pyotp.TOTP(secret).now()})
    assert r.status_code == 200, r.text
    return secret, r.json()["access_token"], setup


def wrong(secret):
    good = {pyotp.TOTP(secret).at(__import__("time").time() + d) for d in (-60, -30, 0, 30, 60)}
    return next(c for c in ("000000", "111111", "222222", "333333", "444444", "555555") if c not in good)


def test_password_alone_gives_no_access(client):
    body = login(client, "mfa_user").json()
    assert body["mfa_setup_required"] is True and body["access_token"] == ""
    h = bearer(body["setup_token"])
    for path in ("/auth/me", "/indicators", "/analysis/stats"):
        assert client.get(path, headers=h).status_code == 401
    assert client.post("/indicators", headers=h, json={"value": "evil.test"}).status_code == 401


def test_old_session_without_mfa_stops_working(client):
    token = auth.create_access_token("mfa_user", "viewer", "T")
    assert client.get("/indicators", headers=bearer(token)).status_code == 401


def test_enrol_then_code_needed_every_time(client):
    secret, token, _ = enrol(client, "mfa_user")
    assert client.get("/indicators", headers=bearer(token)).status_code == 200
    assert login(client, "mfa_user").json() | {"token_type": ""} == {
        "access_token": "", "token_type": "", "mfa_required": True,
        "mfa_setup_required": False, "setup_token": ""}
    assert login(client, "mfa_user", wrong(secret)).status_code == 401
    assert login(client, "mfa_user", pyotp.TOTP(secret).now()).json()["access_token"]


def test_wrong_code_does_not_turn_mfa_on(client):
    setup = login(client, "mfa_user").json()["setup_token"]
    secret = client.post("/auth/mfa/setup", headers=bearer(setup)).json()["secret"]
    assert client.post("/auth/mfa/enable", headers=bearer(setup), json={"code": wrong(secret)}).status_code == 400
    assert login(client, "mfa_user").json()["mfa_setup_required"] is True


def test_enrolled_authenticator_cannot_be_replaced(client):
    secret, token, setup = enrol(client, "mfa_user")
    for t in (token, setup):
        assert client.post("/auth/mfa/setup", headers=bearer(t)).status_code == 409
    assert login(client, "mfa_user", pyotp.TOTP(secret).now()).json()["access_token"]


def test_code_guessing_locks_the_account(client):
    secret, _, _ = enrol(client, "mfa_user")
    for _ in range(5):
        assert login(client, "mfa_user", wrong(secret)).status_code == 401
    assert login(client, "mfa_user", pyotp.TOTP(secret).now()).status_code == 429


def test_admin_reset_and_cli_reset(client):
    _, user_token, _ = enrol(client, "mfa_user")
    _, admin_token, _ = enrol(client, "mfa_admin")
    uid = client.get("/auth/me", headers=bearer(user_token)).json()["id"]
    assert client.patch(f"/admin/users/{uid}", headers=bearer(user_token), json={"mfa_enabled": False}).status_code == 403
    r = client.patch(f"/admin/users/{uid}", headers=bearer(admin_token), json={"mfa_enabled": False})
    assert r.status_code == 200 and r.json()["mfa_enabled"] is False
    assert client.get("/indicators", headers=bearer(user_token)).status_code == 401
    assert login(client, "mfa_user").json()["mfa_setup_required"] is True
    assert cli.main(["reset-mfa", "mfa_admin"]) == 0
    assert login(client, "mfa_admin").json()["mfa_setup_required"] is True
    assert cli.main(["reset-mfa", "nobody"]) == 1
