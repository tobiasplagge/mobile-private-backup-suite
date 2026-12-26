import ssl
from pathlib import Path

import httpx
from conftest import PASSWORD, Api
from fastapi.testclient import TestClient
from ibs_web.gateway import create_gateway, redirect_app
from ibs_web.tls import ensure_certificate


def test_setup_needs_code_and_happens_once(paths: dict[str, Path]) -> None:
    api = Api(paths)
    body = {"code": "wrong", "username": "a", "password": "x" * 12}
    assert api.post("/api/setup", body).status_code == 403
    api.setup(paths)
    assert api.post("/api/setup", body).status_code == 409
    assert api.post("/api/recovery/new").status_code == 409
    assert not (paths["secrets"] / "setup-code.txt").exists()


def test_viewer_cannot_see_foreign_account(api: Api) -> None:
    mine, foreign = api.account("A"), api.account("B")
    api.run()
    snapshot = api.client.get(f"/api/accounts/{foreign}/snapshots").json()[0]["id"]
    api.post("/api/users", {"username": "viewer", "password": PASSWORD, "accounts": [mine]})
    viewer = TestClient(api.app, base_url="https://testserver")
    csrf = viewer.post("/api/login", json={"username": "viewer", "password": PASSWORD}).json()["csrf"]
    assert [a["id"] for a in viewer.get("/api/accounts").json()] == [mine]
    base = f"/api/accounts/{foreign}"
    for url in (f"{base}/snapshots", f"{base}/versions?path=x", f"{base}/compare?old=a&new=b",
                *(f"{base}/snapshots/{snapshot}/{leaf}?path=Fotos/bild.png"
                  for leaf in ("items", "content", "preview", "zip"))):
        assert viewer.get(url).status_code == 404, url
    assert viewer.get("/api/storage").status_code == 403
    headers = {"x-csrf-token": csrf}
    assert viewer.post(f"/api/accounts/{mine}/jobs/backup", headers=headers).status_code == 403
    assert viewer.post("/api/accounts", json={"name": "x", "source": "export"},
                       headers=headers).status_code == 403


def test_csrf_login_throttle_and_traversal(api: Api) -> None:
    body = {"name": "x", "source": "export"}
    assert api.post("/api/accounts", body, csrf=False).status_code == 403
    assert api.post("/api/accounts", {"name": "x", "source": "../secrets"}).status_code == 400
    anonymous = TestClient(api.app, base_url="https://testserver")
    assert anonymous.get("/api/accounts").status_code == 401
    codes = [anonymous.post("/api/login", json={"username": "admin", "password": "no"}).status_code
             for _ in range(6)]
    assert codes == [401] * 5 + [429]


def test_gateway_headers_hosts_and_forwarding(api: Api, tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<p>gui</p>")
    gateway = create_gateway("http://core", tmp_path, ["testserver"], httpx.ASGITransport(app=api.app))
    client = TestClient(gateway, base_url="https://testserver")
    page = client.get("/../../etc/passwd")
    assert page.text == "<p>gui</p>" and "default-src 'self'" in page.headers["content-security-policy"]
    assert client.get("/", headers={"host": "evil.example"}).status_code == 400
    login = client.post("/api/login", json={"username": "admin", "password": PASSWORD})
    cookie = login.headers["set-cookie"].lower()
    assert all(flag in cookie for flag in ("secure", "httponly", "samesite=strict"))
    assert client.get("/api/session").json()["user"] == "admin"
    plain = TestClient(redirect_app(["testserver"], 8443), base_url="http://testserver")
    moved = plain.get("/a", follow_redirects=False)
    assert moved.status_code == 308 and moved.headers["location"] == "https://testserver:8443/a"


def test_certificate(tmp_path: Path) -> None:
    cert, key, first = ensure_certificate(tmp_path, ["nas.local", "192.168.1.10"])
    assert ensure_certificate(tmp_path, ["nas.local", "192.168.1.10"])[2] == first
    assert ensure_certificate(tmp_path, ["other.local"])[2] != first
    server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server.load_cert_chain(cert, key)
    (tmp_path / "selfsigned").unlink()  # now it counts as the user's own certificate
    own = cert.read_bytes()
    ensure_certificate(tmp_path, ["third.local"])
    assert cert.read_bytes() == own


def test_storage_and_session_extension(api: Api) -> None:
    anonymous = TestClient(api.app, base_url="https://testserver")
    assert anonymous.get("/api/storage").status_code == 401
    assert anonymous.post("/api/session/extend").status_code == 401
    api.account()
    assert api.client.get("/api/storage").json()["total"] > 0
    assert api.post("/api/session/extend", csrf=False).status_code == 403
    result = api.post("/api/session/extend")
    assert result.json()["remaining"] == 8 * 3600
    assert "httponly" in result.headers["set-cookie"].lower()
    api.post("/api/logout")
    assert api.post("/api/session/extend").status_code == 401


def test_progress_scoped_to_job(api: Api) -> None:
    first, second = api.account(), api.account()
    scheduler = api.app.state.scheduler
    scheduler._advance(first, 123)
    assert scheduler.activity(first)["progress"] == {"files": 1, "bytes": 123}
    assert scheduler.activity(second)["progress"] == {"files": 0, "bytes": 0}
    api.run()
    assert scheduler.activity(first)["progress"] == {"files": 0, "bytes": 0}
