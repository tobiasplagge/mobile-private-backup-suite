import asyncio
import logging
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from conftest import Api
from fake_google import ACCESS, CLIENT_ID, CLIENT_SECRET, REFRESH, FakeGoogle
from ibs_core import export, gdrive
from ibs_core.service import create_app
from ibs_web import egress


@pytest.fixture
def google() -> FakeGoogle:
    return FakeGoogle()


@pytest.fixture
def api(paths: dict[str, Path], google: FakeGoogle) -> Api:
    result = Api(paths)
    result.app = create_app(paths["archive"], paths["state"], paths["secrets"], paths["import"],
                            start_scheduler=False, drive_transport=google.transport)
    result.client = type(result.client)(result.app, base_url="https://testserver")
    result.setup(paths)
    return result


def login(api: Api, account_id: str | None = None):
    body = {"name": "Drive", "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET,
            "account_id": account_id}
    started = api.post("/api/google/start", body).json()
    query = parse_qs(urlsplit(started["auth_url"]).query)
    assert query["scope"] == [gdrive.SCOPE] and query["code_challenge_method"] == ["S256"]
    address = f"{gdrive.REDIRECT_URI}?code=fake-code&state={query['state'][0]}"
    return api.post("/api/google/finish", {"flow_id": started["flow_id"], "redirect_url": address})


def backup(api: Api, account: str) -> dict:
    api.post(f"/api/accounts/{account}/jobs/backup")
    api.run()
    return next(a for a in api.client.get("/api/accounts").json() if a["id"] == account)


def items(api: Api, account: str) -> tuple[str, dict[str, int]]:
    snapshot = api.client.get(f"/api/accounts/{account}/snapshots").json()[0]["id"]
    manifest = api.app.state.vault.repository(account).manifest(snapshot)
    return snapshot, {e["path"]: e["size"] for e in manifest["entries"]}


def test_backup_recovery_and_no_secret_leaks(api: Api, paths: dict[str, Path], google: FakeGoogle,
                                             tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    account = login(api).json()["id"]
    api.run()
    state = api.client.get("/api/accounts").json()[0]
    assert state["last_run"]["result"] == "COMPLETE" and state["last_run"]["files"] == 2
    assert set(items(api, account)[1]) == {"Dokumente/notiz.txt", "Bericht.docx"}
    seen = api.client.get("/api/accounts").text + api.client.get(f"/api/accounts/{account}/snapshots").text
    disk = b"".join(p.read_bytes() for d in ("archive", "state", "secrets")
                    for p in paths[d].rglob("*") if p.is_file())
    for secret in (CLIENT_SECRET, REFRESH, ACCESS):
        assert secret not in seen + caplog.text and secret.encode() not in disk
    assert b"hallo drive" not in disk and b"notiz.txt" not in disk
    # read-only: besides the token endpoint nothing but GET
    assert all(m == "GET" or url == gdrive.TOKEN_URL for m, url in google.requests)
    count, failures = export.recover(paths["archive"], api.recovery, tmp_path / "restored")
    assert (count, failures) == (2, [])
    assert (tmp_path / "restored" / account / "files" / "Dokumente" / "notiz.txt").read_bytes() \
        == b"hallo drive"


def test_unchanged_files_are_not_downloaded_again(api: Api, google: FakeGoogle) -> None:
    account = login(api).json()["id"]
    api.run()
    google.requests.clear()
    google.content["doc"] = b"DOCX-EXPORT-with-other-bytes"  # exports are not byte-stable
    assert backup(api, account)["last_run"]["result"] == "COMPLETE"
    assert google.downloads() == []
    google.add("note", "notiz.txt", b"neue fassung", parent="docs")
    assert backup(api, account)["last_run"]["result"] == "COMPLETE"
    assert len(google.downloads()) == 1
    assert items(api, account)[1]["Dokumente/notiz.txt"] == len(b"neue fassung")


def test_names_trash_and_shared_items(api: Api, google: FakeGoogle) -> None:
    google.add("dup-one", "a.txt", b"1")
    google.add("dup-two", "a.txt", b"2")
    google.add("slash", "x/y", b"3")
    google.add("dots", "..", b"4")
    google.add("bin", "weg.txt", b"5", trashed=True)
    google.add("shared", "fremd.txt", b"6", parent="unknown", ownedByMe=False)
    google.add("form", "Umfrage", mime=gdrive.NATIVE + "form")
    account = login(api).json()["id"]
    api.run()
    snapshot, found = items(api, account)
    assert {"a.txt", "a (dup-tw).txt", "x\u2215y", "_Papierkorb/weg.txt"} <= set(found)
    assert not any(".." in p.split("/") for p in found)
    info = api.client.get(f"/api/accounts/{account}/snapshots").json()[0]
    assert info["status"] == "COMPLETE" and len(info["skipped"]) == 2


@pytest.mark.parametrize("fault", ["incomplete", "broken_page"])
def test_incomplete_listing_creates_no_snapshot(api: Api, google: FakeGoogle, fault: str) -> None:
    setattr(google, fault, True)
    account = login(api).json()["id"]
    api.run()
    assert api.client.get("/api/accounts").json()[0]["last_run"]["result"] == "FAILED"
    assert api.client.get(f"/api/accounts/{account}/snapshots").json() == []


def test_bad_checksum_and_export_limit_are_partial(api: Api, google: FakeGoogle) -> None:
    google.content["note"] = b"changed while loading"  # metadata still describes the old bytes
    google.content["doc"] = b"x" * 2000
    account = login(api).json()["id"]
    api.run()
    info = api.client.get(f"/api/accounts/{account}/snapshots").json()[0]
    assert info["status"] == "PARTIAL" and info["files"] == 0
    assert any("10 MB" in e["error"] for e in info["errors"])
    assert api.client.get("/api/accounts").json()[0]["last_success"] is None


def test_retry_and_expired_login(api: Api, google: FakeGoogle) -> None:
    api.app.state.scheduler.drive_options["sleep"] = lambda _: None
    account = login(api).json()["id"]
    google.failures = [503, 429, 401]
    api.run()
    assert api.client.get("/api/accounts").json()[0]["last_run"]["result"] == "COMPLETE"
    google.revoked = True
    state = backup(api, account)
    assert state["auth"] == "REAUTH_REQUIRED" and state["last_run"]["error"] == "REAUTH_REQUIRED"
    api.app.state.scheduler.tick()
    assert api.app.state.scheduler.jobs.empty()
    google.revoked, google.user = False, "someone-else"
    assert login(api, account).status_code == 409  # never mix two Google accounts
    google.user = "user-1"
    assert login(api, account).status_code == 200
    api.run()
    assert api.client.get("/api/accounts").json()[0]["auth"] == "READY"


def test_login_rejects_wrong_scope_state_and_reuse(api: Api, google: FakeGoogle) -> None:
    google.scope = gdrive.SCOPE + " https://www.googleapis.com/auth/drive"
    assert login(api).status_code == 400
    google.scope = gdrive.SCOPE
    body = {"name": "Drive", "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET}
    started = api.post("/api/google/start", body).json()
    wrong = {"flow_id": started["flow_id"], "redirect_url": gdrive.REDIRECT_URI + "?code=c&state=no"}
    assert api.post("/api/google/finish", wrong).status_code == 400
    state = parse_qs(urlsplit(started["auth_url"]).query)["state"][0]
    good = wrong | {"redirect_url": f"{gdrive.REDIRECT_URI}?code=c&state={state}"}
    assert api.post("/api/google/finish", good).status_code == 200
    assert api.post("/api/google/finish", good).status_code == 400
    assert api.client.get("/api/accounts").json()[0]["type"] == "gdrive"


def test_only_allowlisted_paths(google: FakeGoogle) -> None:
    drive = gdrive.Drive({}, transport=google.transport)
    for path in ("/files/abc/permissions", "/files/../about", "/drives", "/files/a?x=1"):
        with pytest.raises(gdrive.DriveError), drive.get(path, {}):
            pass
    assert google.requests == []


def test_egress_allows_only_google() -> None:
    assert egress.allowed("CONNECT www.googleapis.com:443 HTTP/1.1") == "www.googleapis.com"
    for line in ("CONNECT evil.example:443 HTTP/1.1", "CONNECT www.googleapis.com:80 HTTP/1.1",
                 "GET http://www.googleapis.com/ HTTP/1.1", "CONNECT 169.254.169.254:443 HTTP/1.1", ""):
        assert egress.allowed(line) is None

    async def refused() -> bytes:
        server = await asyncio.start_server(egress.handle, "127.0.0.1", 0)
        async with server:
            reader, writer = await asyncio.open_connection(*server.sockets[0].getsockname()[:2])
            writer.write(b"CONNECT evil.example:443 HTTP/1.1\r\n\r\n")
            answer = await reader.read()
            writer.close()
            return answer

    assert asyncio.run(refused()).startswith(b"HTTP/1.1 403")


class Broken(httpx.SyncByteStream):
    def __iter__(self):
        yield b"hal"
        raise httpx.ReadError("connection lost")


def flaky(google: FakeGoogle, api: Api, fail) -> None:
    """Route the core through `fail(request)`; a None result passes on to the fake."""
    def handle(request: httpx.Request) -> httpx.Response:
        return fail(request) or google.handle(request)

    options = api.app.state.scheduler.drive_options
    options["transport"], options["sleep"] = httpx.MockTransport(handle), lambda _: None


def note_download(request: httpx.Request) -> bool:
    return "/files/note" in str(request.url)


@pytest.mark.parametrize("kind", ["connect", "midstream"])
def test_short_outage_is_retried(api: Api, google: FakeGoogle, kind: str) -> None:
    login(api)
    done: list[bool] = []

    def fail(request: httpx.Request):
        if note_download(request) and not done:
            done.append(True)
            if kind == "connect":
                raise httpx.ConnectError("reset")
            return httpx.Response(200, stream=Broken())
        return None

    flaky(google, api, fail)
    api.run()
    state = api.client.get("/api/accounts").json()[0]
    assert done and state["last_run"]["result"] == "COMPLETE"


def test_lasting_outage_fails_without_snapshot_and_resumes(api: Api, google: FakeGoogle) -> None:
    account = login(api).json()["id"]
    google.add("late", "zuletzt.txt", b"later file")
    down = [True]

    def fail(request: httpx.Request):
        if down[0] and "/files/late" in str(request.url):
            raise httpx.ConnectError("offline")
        return None

    flaky(google, api, fail)
    api.run()
    state = api.client.get("/api/accounts").json()[0]
    assert state["last_run"]["result"] == "FAILED" and state["last_success"] is None
    assert api.client.get(f"/api/accounts/{account}/snapshots").json() == []
    down[0] = False
    google.requests.clear()
    assert backup(api, account)["last_run"]["result"] == "COMPLETE"
    assert not any("/files/note" in url for url in google.downloads())  # already stored


def test_folder_named_like_the_trash_does_not_collide(api: Api, google: FakeGoogle,
                                                      tmp_path: Path, paths: dict[str, Path]) -> None:
    google.add("fake-bin", "_Papierkorb", mime=gdrive.FOLDER)
    google.add("inside", "x.txt", b"kept", parent="fake-bin")
    google.add("trashed", "x.txt", b"deleted", parent="_missing_", trashed=True)
    google.files["trashed"]["parents"] = ["root"]
    google.add("dir", "_Papierkorb", mime=gdrive.FOLDER)
    google.files["trashed"]["name"] = "x.txt"
    account = login(api).json()["id"]
    api.run()
    snapshot, found = items(api, account)
    assert len(found) == 4  # two default files plus both x.txt under different paths
    count, failures = export.recover(paths["archive"], api.recovery, tmp_path / "restored")
    assert (count, failures) == (4, [])


def test_egress_tunnels_bytes(monkeypatch: pytest.MonkeyPatch) -> None:
    real = asyncio.open_connection

    async def scenario() -> tuple[bytes, bytes]:
        async def echo(reader, writer):
            writer.write(await reader.read(100))
            await writer.drain()
            writer.close()

        target = await asyncio.start_server(echo, "127.0.0.1", 0)
        proxy = await asyncio.start_server(egress.handle, "127.0.0.1", 0)

        async def upstream(host, port, **kwargs):
            if port == 443:  # stands in for Google, nothing leaves this machine
                return await real(*target.sockets[0].getsockname()[:2])
            return await real(host, port, **kwargs)

        monkeypatch.setattr(asyncio, "open_connection", upstream)
        async with target, proxy:
            reader, writer = await real(*proxy.sockets[0].getsockname()[:2])
            writer.write(b"CONNECT www.googleapis.com:443 HTTP/1.1\r\n\r\n")
            status = await reader.readuntil(b"\r\n\r\n")
            writer.write(b"ping")
            answer = await reader.read(100)
            writer.close()
            return status, answer

    status, answer = asyncio.run(asyncio.wait_for(scenario(), 10))
    assert status.startswith(b"HTTP/1.1 200") and answer == b"ping"


def test_flow_extension_bound_to_session(api: Api) -> None:
    from conftest import PASSWORD

    body = {"name": "Drive", "client_id": CLIENT_ID, "client_secret": CLIENT_SECRET}
    flow = api.post("/api/google/start", body).json()
    token = {"flow_id": flow["flow_id"]}
    assert api.post("/api/google/extend", token, csrf=False).status_code == 403
    assert api.post("/api/google/extend", token).json()["remaining"] == flow["remaining"]
    other = type(api.client)(api.app, base_url="https://testserver")
    csrf = other.post("/api/login", json={"username": "admin", "password": PASSWORD}).json()["csrf"]
    assert other.post("/api/google/extend", json=token, headers={"x-csrf-token": csrf}).status_code == 400
