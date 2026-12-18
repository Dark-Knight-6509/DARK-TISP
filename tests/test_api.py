"""End-to-end API smoke tests using FastAPI's TestClient."""
import pytest
from fastapi.testclient import TestClient

from dark_tisp.database import init_db
from dark_tisp.main import app
from dark_tisp.seed import run as seed


@pytest.fixture(scope="module")
def client():
    init_db()
    seed()
    with TestClient(app) as c:
        yield c


def _login(client, username, password):
    r = client.post("/auth/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_health(client):
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json()["service"] == "dark-tisp"


def test_login_and_me(client):
    token = _login(client, "analyst", "Analyst!Passw0rd!")
    r = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.json()["role"] == "analyst"


def test_bad_login(client):
    r = client.post("/auth/login", json={"username": "analyst", "password": "wrong"})
    assert r.status_code == 401


def test_submit_and_list_indicator(client):
    token = _login(client, "analyst", "Analyst!Passw0rd!")
    h = {"Authorization": f"Bearer {token}"}
    r = client.post("/indicators", headers=h,
                    json={"value": "9.9.9[.]9", "tags": ["c2"], "tlp": "amber"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["type"] == "ip-addr"
    assert body["value"] == "9.9.9.9"       # refanged + normalized
    r = client.get("/indicators?q=9.9.9.9", headers=h)
    assert any(i["value"] == "9.9.9.9" for i in r.json())


def test_rbac_viewer_cannot_submit(client):
    token = _login(client, "viewer", "Viewer!Passw0rd!")
    r = client.post("/indicators", headers={"Authorization": f"Bearer {token}"},
                    json={"value": "evil.test"})
    assert r.status_code == 403


def test_analysis_and_stix(client):
    token = _login(client, "analyst", "Analyst!Passw0rd!")
    h = {"Authorization": f"Bearer {token}"}
    assert client.get("/analysis/report", headers=h).status_code == 200
    bundle = client.get("/share/stix", headers=h).json()
    assert bundle["type"] == "bundle"


def test_taxii_discovery(client):
    r = client.get("/taxii2/")
    assert r.status_code == 200
    assert "api_roots" in r.json()
