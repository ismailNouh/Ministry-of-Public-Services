import os
import tempfile

_tmp = tempfile.mkdtemp()
os.environ.update(
    SECRET_KEY="x" * 48,
    DATABASE_URL=f"sqlite:///{_tmp}/test.db",
    UPLOAD_DIR=f"{_tmp}/uploads",
    ADMIN_EMAIL="admin@test.gov",
    ADMIN_PASSWORD="correct-horse-battery",
    FRONTEND_DIR=f"{_tmp}/nofrontend",
)

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.routers import auth, public

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def reset_limits():
    for lim in (auth.login_limit, public.contact_limit, public.request_limit):
        lim.hits.clear()


@pytest.fixture(scope="module")
def admin_headers(client):
    r = client.post("/api/auth/login", data={"username": "admin@test.gov", "password": "correct-horse-battery"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_seeded_public_content(client):
    assert len(client.get("/api/departments").json()) == 6
    assert len(client.get("/api/services").json()) == 3


def test_login_rejects_bad_credentials(client):
    assert client.post("/api/auth/login", data={"username": "admin@test.gov", "password": "nope"}).status_code == 401
    assert client.post("/api/auth/login", data={"username": "ghost@test.gov", "password": "nope"}).status_code == 401


def test_login_rate_limited(client):
    codes = [client.post("/api/auth/login", data={"username": "a@b.gov", "password": "x"}).status_code for _ in range(12)]
    assert codes[-1] == 429


def test_admin_endpoints_require_token(client):
    for path in ("/api/admin/messages", "/api/admin/news", "/api/admin/service-requests", "/api/admin/users"):
        assert client.get(path).status_code == 401
    assert client.post("/api/admin/upload", files={"file": ("a.png", PNG)}).status_code == 401
    assert client.get("/api/admin/news", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_contact_flow(client, admin_headers):
    r = client.post("/api/contact", json={"name": "Amina", "email": "amina@example.com", "subject": "Hello", "message": "I have a question."})
    assert r.status_code == 201
    bad = client.post("/api/contact", json={"name": "A", "email": "not-an-email", "subject": "x", "message": "short"})
    assert bad.status_code == 422
    msgs = client.get("/api/admin/messages", headers=admin_headers).json()
    assert msgs and msgs[0]["is_read"] is False
    mid = msgs[0]["id"]
    assert client.patch(f"/api/admin/messages/{mid}/read", headers=admin_headers).json()["is_read"] is True
    assert client.delete(f"/api/admin/messages/{mid}", headers=admin_headers).status_code == 204


def test_contact_rate_limited(client):
    body = {"name": "Spam", "email": "s@example.com", "subject": "spam spam", "message": "spam spam spam"}
    codes = [client.post("/api/contact", json=body).status_code for _ in range(7)]
    assert codes[:5] == [201] * 5 and codes[5] == 429


def test_news_publish_visibility(client, admin_headers):
    r = client.post("/api/admin/news", headers=admin_headers, json={"title": "Reform Launch", "body": "Body", "published": False})
    assert r.status_code == 201
    item = r.json()
    assert item["slug"] == "reform-launch"
    assert client.get("/api/news/reform-launch").status_code == 404  # draft hidden
    item_in = {"title": "Reform Launch", "body": "Body", "published": True}
    assert client.put(f"/api/admin/news/{item['id']}", headers=admin_headers, json=item_in).status_code == 200
    assert client.get("/api/news/reform-launch").status_code == 200
    dup = client.post("/api/admin/news", headers=admin_headers, json={"title": "Reform Launch", "published": True}).json()
    assert dup["slug"] != "reform-launch"  # unique slug


def test_service_request_flow(client, admin_headers):
    sid = client.get("/api/services").json()[0]["id"]
    r = client.post("/api/service-requests", json={"service_id": sid, "name": "Hassan", "email": "h@example.com", "details": "Please help me."})
    assert r.status_code == 201 and r.json()["reference"].startswith("MPS-")
    assert client.post("/api/service-requests", json={"service_id": 9999, "name": "Hassan", "email": "h@example.com", "details": "Please help me."}).status_code == 404
    rid = client.get("/api/admin/service-requests", headers=admin_headers).json()[0]["id"]
    assert client.patch(f"/api/admin/service-requests/{rid}/status", headers=admin_headers, json={"status": "done"}).json()["status"] == "done"
    assert client.patch(f"/api/admin/service-requests/{rid}/status", headers=admin_headers, json={"status": "bogus"}).status_code == 422


def test_media_and_forms_crud(client, admin_headers):
    m = client.post("/api/admin/media", headers=admin_headers, json={"kind": "photo", "title": "Opening", "url": "/uploads/a.png"})
    assert m.status_code == 201
    assert client.post("/api/admin/media", headers=admin_headers, json={"kind": "audio", "title": "Opening", "url": "/x"}).status_code == 422
    assert len(client.get("/api/media?kind=photo").json()) == 1
    f = client.post("/api/admin/forms", headers=admin_headers, json={"title": "Leave Form", "file_url": "/uploads/f.pdf"}).json()
    assert client.get("/api/forms").json()[0]["title"] == "Leave Form"
    assert client.delete(f"/api/admin/forms/{f['id']}", headers=admin_headers).status_code == 204
    assert client.get(f"/api/admin/forms/{f['id']}", headers=admin_headers).status_code == 404


def test_upload_rules(client, admin_headers):
    ok = client.post("/api/admin/upload", headers=admin_headers, files={"file": ("photo.png", PNG)})
    assert ok.status_code == 200
    url = ok.json()["url"]
    assert url.startswith("/uploads/") and url.endswith(".png") and "photo" not in url
    assert client.get(url).status_code == 200
    # disallowed type, spoofed content, path tricks
    assert client.post("/api/admin/upload", headers=admin_headers, files={"file": ("x.svg", b"<svg onload=alert(1)>")}).status_code == 415
    assert client.post("/api/admin/upload", headers=admin_headers, files={"file": ("x.html", b"<script>")}).status_code == 415
    assert client.post("/api/admin/upload", headers=admin_headers, files={"file": ("evil.png", b"<script>alert(1)</script>")}).status_code == 415
    assert client.post("/api/admin/upload", headers=admin_headers, files={"file": ("../../evil.png", PNG)}).status_code == 200


def test_user_management_and_roles(client, admin_headers):
    r = client.post("/api/admin/users", headers=admin_headers,
                    json={"email": "editor@test.gov", "password": "long-enough-password", "role": "editor"})
    assert r.status_code == 201
    assert client.post("/api/admin/users", headers=admin_headers,
                       json={"email": "EDITOR@test.gov", "password": "long-enough-password"}).status_code == 409
    assert client.post("/api/admin/users", headers=admin_headers, json={"email": "x@test.gov", "password": "short"}).status_code == 422
    tok = client.post("/api/auth/login", data={"username": "editor@test.gov", "password": "long-enough-password"}).json()["access_token"]
    eh = {"Authorization": f"Bearer {tok}"}
    assert client.get("/api/admin/news", headers=eh).status_code == 200      # editors can manage content
    assert client.get("/api/admin/users", headers=eh).status_code == 403     # but not users
    # deactivated users are locked out even with a valid token
    uid = r.json()["id"]
    assert client.patch(f"/api/admin/users/{uid}/active?active=false", headers=admin_headers).status_code == 200
    assert client.get("/api/admin/news", headers=eh).status_code == 401


def test_cannot_deactivate_self(client, admin_headers):
    me = client.get("/api/auth/me", headers=admin_headers).json()
    assert client.patch(f"/api/admin/users/{me['id']}/active?active=false", headers=admin_headers).status_code == 400


def test_change_password(client, admin_headers):
    assert client.post("/api/auth/change-password", headers=admin_headers,
                       json={"current_password": "wrong", "new_password": "another-long-password"}).status_code == 400
