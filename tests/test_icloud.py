import base64
import io
import json
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pytest
import requests
from conftest import Api
from fastapi.testclient import TestClient
from ibs_core import icloud
from ibs_core.gdrive import ReauthRequired
from ibs_core.service import create_app
from ibs_core.store import Repository
from ibs_web import egress

SECRET = "apple-canary-password-4711"
TOKEN = "session-token-canary-4711"


class Version:
    def __init__(self, data: bytes, type_: str, name: str):
        self.data, self.type, self.size = data, type_, len(data)
        self.url, self.checksum = f"https://cvws.icloud-content.com/{name}", name


class Key:
    def __init__(self, value: str):
        self.value = value


class LiveKey(Key):
    pass


class Asset:
    def __init__(self, record: str, name: str, versions: dict[Any, Version]):
        self.versions, self.name = versions, name
        self.asset_date = datetime(2026, 3, 4, 5, 6, tzinfo=timezone.utc)
        self._asset_record = {"recordName": record, "fields": {"unknownField": {"value": "kept"}}}
        self._master_record = {"recordName": "M" + record, "fields": {
            "resOriginalRes": {"value": {"downloadURL": "https://signed.example/secret", "size": 1}},
            "wrappingKey": {"value": "key-material"}}}

    def calculate_filename(self) -> str:
        return self.name

    def download(self, session: "Library", url: str) -> requests.Response:
        session.downloads += 1
        response = requests.Response()
        response.status_code = 206
        response.raw = io.BytesIO(next(v.data for v in self.versions.values() if v.url == url))
        return response


class Album(list):
    expected: int | None = None

    def __len__(self) -> int:
        return self.expected if self.expected is not None else super().__len__()


class Library:
    def __init__(self) -> None:
        live = {Key("original"): Version(b"photo" * 100, "public.heic", "a"),
                LiveKey("original"): Version(b"motion" * 100, "com.apple.quicktime-movie", "b"),
                Key("medium"): Version(b"preview", "public.jpeg", "c"),
                Key("adjusted"): Version(b"edited" * 100, "public.jpeg", "d")}
        self.all = Album([Asset("1", "IMG_1.HEIC", live),
                          Asset("2", "IMG_1.HEIC", {Key("original"): Version(b"other", "public.heic", "e")})])
        self.hidden = Album()
        self.downloads = 0
        self.session = self


class Apple:
    """Stands for icloud.Client: password, code 123456, then a session file."""

    def __init__(self) -> None:
        self.library_, self.trusted, self.approvals, self.approve = Library(), False, 0, True

    def __call__(self, apple_id: str, password: str | None, session: dict[str, str] | None) -> "Apple":
        if not session and password != SECRET:
            raise ReauthRequired
        self.trusted = bool(session)
        return self

    def needs_code(self) -> bool:
        return not self.trusted

    def phones(self) -> list[dict[str, Any]]:
        return [{"id": 1, "number": "**11"}]

    def push_code(self) -> None:
        pass

    def send_sms(self, phone_id: int) -> None:
        pass

    def verify_code(self, code: str, phone_id: int | None) -> None:
        if code != "123456":
            raise icloud.CodeRejected
        self.trusted = True

    def approve_protected_data(self) -> None:
        self.approvals += 1
        if not self.approve:
            raise icloud.ApprovalRequired

    def library(self) -> Library:
        return self.library_

    def session_files(self) -> dict[str, str]:
        return {"session": base64.b64encode(TOKEN.encode()).decode()} if self.trusted else {}

    def close(self) -> None:
        pass


@pytest.fixture
def apple() -> Apple:
    return Apple()


@pytest.fixture
def cloud(paths: dict[str, Path], apple: Apple) -> Api:
    api = Api(paths)
    api.app = create_app(paths["archive"], paths["state"], paths["secrets"], paths["import"],
                         start_scheduler=False, icloud_factory=apple)
    api.client = TestClient(api.app, base_url="https://testserver")
    api.setup(paths)
    return api


def connect(api: Api, **extra: Any) -> str:
    body = {"name": "iPhone", "apple_id": "test@example.com", "password": SECRET} | extra
    flow = api.post("/api/icloud/start", body).json()
    assert api.post("/api/icloud/finish", {"flow_id": flow["flow_id"], "code": "000000"}).status_code == 400
    done = api.post("/api/icloud/finish", {"flow_id": flow["flow_id"], "code": "123456"})
    assert done.status_code == 200, done.text
    return str(done.json()["id"])


def test_login_backup_and_no_secret_leaks(cloud: Api, apple: Apple, paths: dict[str, Path]) -> None:
    account = connect(cloud)
    cloud.run()
    base = f"/api/accounts/{account}/snapshots"
    snapshot = cloud.client.get(base).json()[0]
    assert snapshot["status"] == "COMPLETE", snapshot["errors"]
    names = [f["path"] for f in cloud.client.get(f"{base}/{snapshot['id']}/items?search=_").json()["files"]]
    assert "Fotos/2026/03/IMG_1.HEIC" in names and "Fotos/2026/03/IMG_1.MOV" in names
    assert "Fotos/2026/03/IMG_1_bearbeitet.jpg".lower() in [n.lower() for n in names]
    assert len([n for n in names if n.startswith("Fotos/")]) == 4  # both assets, no preview
    raw = cloud.client.get(f"{base}/{snapshot['id']}/content",
                           params={"path": "Metadaten/2026/03/IMG_1.HEIC.json"}).json()
    assert raw["asset"]["fields"]["unknownField"]["value"] == "kept"
    assert "signed.example" not in json.dumps(raw) and "key-material" not in json.dumps(raw)
    stored = b"".join(p.read_bytes() for root in ("archive", "state")
                      for p in paths[root].rglob("*") if p.is_file())
    assert SECRET.encode() not in stored and TOKEN.encode() not in stored
    vault = cloud.app.state.vault
    assert "password" not in vault.read()["credentials"][account]  # not asked to remember it
    assert "credentials" not in cloud.client.get("/api/accounts").text
    downloads = apple.library_.downloads
    cloud.post(f"/api/accounts/{account}/jobs/backup")
    cloud.run()
    assert apple.library_.downloads == downloads  # unchanged files are not fetched again


def test_incomplete_listing_is_partial(cloud: Api, apple: Apple) -> None:
    apple.library_.all.expected = 3
    account = connect(cloud)
    cloud.run()
    assert cloud.client.get(f"/api/accounts/{account}/snapshots").json()[0]["status"] == "PARTIAL"


def test_adp_approval_and_expired_session(cloud: Api, apple: Apple) -> None:
    apple.approve = False
    account = connect(cloud, adp=True)
    cloud.run()
    record = cloud.client.get("/api/accounts").json()[0]
    assert record["last_run"]["error"] == "ADP_APPROVAL_REQUIRED" and record["auth"] == "READY"
    cloud.app.state.scheduler.tick()
    assert cloud.app.state.scheduler.jobs.empty()  # no hourly notification on the Apple devices
    with cloud.app.state.vault.update() as state:
        state["credentials"][account]["session"] = {}
    cloud.post(f"/api/accounts/{account}/jobs/backup")
    cloud.run()
    assert cloud.client.get("/api/accounts").json()[0]["auth"] == "REAUTH_REQUIRED"


def test_login_is_admin_only_bound_and_throttled(cloud: Api) -> None:
    body = {"name": "x", "apple_id": "test@example.com", "password": "wrong"}
    assert cloud.post("/api/icloud/start", body, csrf=False).status_code == 403
    codes = [cloud.post("/api/icloud/start", body).status_code for _ in range(6)]
    assert codes == [400] * 5 + [429]
    assert cloud.post("/api/icloud/finish", {"flow_id": "x", "code": "123456"}).status_code == 400


def test_only_read_requests_are_permitted() -> None:
    zone = "https://p01-ckdatabasews.icloud.com:443/database/1/com.apple.photos.cloud/production/private"
    assert icloud.permitted("POST", zone + "/records/query?dsid=1")
    assert not icloud.permitted("POST", zone + "/records/modify")
    assert not icloud.permitted("POST", "https://idmsa.apple.com/appleauth/auth/signin")  # raw password
    assert not icloud.permitted("GET", "http://cvws.icloud-content.com/x")
    assert not icloud.permitted("GET", "https://icloud-content.com.evil.example/x")
    assert egress.allowed("CONNECT p123-ckdatabasews.icloud.com:443 HTTP/1.1")
    assert egress.allowed("CONNECT cvws.icloud-content.com:443 HTTP/1.1")
    assert not egress.allowed("CONNECT www.apple.com:443 HTTP/1.1")
    assert not egress.allowed("CONNECT idmsa.apple.com.evil.example:443 HTTP/1.1")


def test_real_library_login_and_download_errors(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    pytest.importorskip("pyicloud_ipd")
    seen: list[str] = []
    boot = {"direct": {"twoSV": {"phoneNumberVerification": {
        "trustedPhoneNumbers": [{"id": 1, "obfuscatedNumber": "••11"}]}}}}
    account = {"dsInfo": {"dsid": "1", "hsaVersion": 2, "hasICloudQualifyingDevice": True},
               "hsaChallengeRequired": True, "hsaTrustedBrowser": False, "webservices": {}}

    def send(self: Any, request: requests.PreparedRequest, **kwargs: Any) -> requests.Response:
        url = request.url or ""
        seen.append(f"{request.method} {url.split('?')[0]}")
        assert kwargs["proxies"] == {"https": "http://proxy:3128"}
        response = requests.Response()
        response.status_code, response.request, response.url = 200, request, url
        body: Any = {}
        kind = "application/json"
        if "icloud-content.com" in url:
            kind = "application/octet-stream"
            if url.endswith("/gone"):
                response.status_code, kind, response.reason = 404, "text/html", "Not Found"
            response.headers["Content-Type"] = kind
            response.raw = io.BytesIO(b"data")
            return response
        if url.endswith("/signin/init"):
            body = {"salt": base64.b64encode(os.urandom(16)).decode(), "c": "c", "iteration": 1000,
                    "b": base64.b64encode(os.urandom(255)).decode(), "protocol": "s2k"}
        elif "/signin/complete" in url:
            response.status_code = 409
            response.headers["X-Apple-Session-Token"] = TOKEN
            response.headers["X-Apple-ID-Session-Id"], response.headers["scnt"] = "sid", "scnt"
        elif url.endswith("/accountLogin"):
            body = account
        elif request.method == "GET" and url.endswith("/appleauth/auth"):
            kind = "text/html"
            body = f'<script type="application/json" class="boot_args">{json.dumps(boot)}</script>'
        response.headers["Content-Type"] = kind
        text = body if isinstance(body, str) else json.dumps(body)
        response._content = text.encode()
        return response

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)
    client = icloud.Client("test@example.com", SECRET, None, "http://proxy:3128")
    assert client.needs_code()
    assert client.phones() == [{"id": 1, "number": "**11"}]
    client.push_code()
    client.send_sms(1)
    assert client.session_files()
    assert "PUT https://idmsa.apple.com/appleauth/auth/verify/phone" in seen
    with pytest.raises(icloud.ICloudError):
        client.service.session.post("https://setup.icloud.com/setup/ws/1/somethingElse")
    assert not any("somethingElse" in s for s in seen)

    from pyicloud_ipd.services.photos import download_asset

    class Real(Asset):
        def download(self, session: Any, url: str) -> requests.Response:
            return download_asset(session, url)

    library = Library()
    library.session = client.service.session
    client.service.session.service.session_data = {}
    Path(client.service.session.service.session_path).parent.mkdir(parents=True, exist_ok=True)
    library.all = Album([Real("1", "gone.jpg", {Key("original"): Version(b"data", "public.jpeg", "gone")}),
                         Real("2", "ok.jpg", {Key("original"): Version(b"data", "public.jpeg", "ok")})])
    result = icloud.run_icloud_backup(Repository(tmp_path, str(uuid.uuid4()), os.urandom(32)), library, "x")
    assert result["status"] == "PARTIAL" and result["errors"] == 1 and result["files"] == 2
    client.close()
