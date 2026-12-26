import hashlib
import io
import shutil
import zipfile
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from conftest import Api
from ibs_core import crypto, export, fsutil
from ibs_core.backup import run_backup
from ibs_core.scheduler import is_due


def hashes(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file()}


def blobs(paths: dict[str, Path]) -> list[Path]:
    return [p for p in paths["archive"].rglob("blobs/**/*") if p.is_file()]


def test_backup_runs_automatically_and_stores_no_plaintext(api: Api, paths: dict[str, Path]) -> None:
    account = api.account()
    api.run()  # queued by account creation, without any manual start
    state = api.client.get("/api/accounts").json()[0]
    assert state["last_run"]["result"] == "COMPLETE" and state["last_run"]["files"] == 3
    snapshot = state["last_run"]["snapshot"]
    api.client.get(f"/api/accounts/{account}/snapshots/{snapshot}/preview",
                   params={"path": "Fotos/bild.png"}).raise_for_status()
    for name in ("archive", "state", "secrets"):
        for file in paths[name].rglob("*"):
            data = file.read_bytes() if file.is_file() else b""
            for canary in (b"CANARY-CONTENT", b"GEHEIM", b"bild.png", b"\x89PNG\r\n\x1a\n", b"JFIF\x00\x01"):
                assert canary not in data and canary.decode("latin1") not in file.name
    assert not list(paths["archive"].rglob("*.part"))


def test_recovery_with_archive_and_key_only(api: Api, paths: dict[str, Path], tmp_path: Path) -> None:
    account = api.account()
    api.run()
    copy = tmp_path / "other-host"
    shutil.copytree(paths["archive"], copy)
    assert export.recover(copy, api.recovery, tmp_path / "restored") == (3, [])
    assert hashes(tmp_path / "restored" / account / "files") == hashes(paths["import"] / "export")
    assert (tmp_path / "restored" / account / "files" / "Fotos" / "leer").is_dir()


def test_versions_dedup_compare(api: Api, paths: dict[str, Path]) -> None:
    account = api.account()
    api.run()
    count = len(blobs(paths))
    (paths["import"] / "export" / "GEHEIM-Dateiname.txt").write_bytes(b"new version")
    (paths["import"] / "export" / "Fotos" / "clip.mp4").unlink()
    api.post(f"/api/accounts/{account}/jobs/backup")
    api.run()
    assert len(blobs(paths)) == count + 1  # old versions stay, unchanged files are not stored twice
    new, old = [s["id"] for s in api.client.get(f"/api/accounts/{account}/snapshots").json()]
    diff = api.client.get(f"/api/accounts/{account}/compare", params={"old": old, "new": new}).json()
    assert diff["changed"] == ["GEHEIM-Dateiname.txt"] and diff["missing"] == ["Fotos/clip.mp4"]
    versions = api.client.get(f"/api/accounts/{account}/versions",
                              params={"path": "GEHEIM-Dateiname.txt"}).json()
    assert len(versions) == 2
    kept = api.client.get(f"/api/accounts/{account}/snapshots/{old}/content",
                          params={"path": "Fotos/clip.mp4"})
    assert kept.content == bytes(range(256)) * 10_000


def test_verify_finds_corruption(api: Api, paths: dict[str, Path]) -> None:
    account = api.account()
    api.run()
    api.post(f"/api/accounts/{account}/jobs/verify")
    api.run()
    assert api.client.get("/api/accounts").json()[0]["last_verify"]["result"] == "COMPLETE"
    victim = max(blobs(paths), key=lambda p: p.stat().st_size)
    data = bytearray(victim.read_bytes())
    data[-20] ^= 1
    victim.write_bytes(data)
    api.post(f"/api/accounts/{account}/jobs/verify")
    api.run()
    report = api.client.get("/api/accounts").json()[0]["last_verify"]
    assert report["result"] == "FAILED" and report["errors"][0]["path"] == "Fotos/clip.mp4"
    complete = api.client.get("/api/accounts").json()[0]["last_success"]
    (paths["import"] / "export" / "neu.txt").write_bytes(b"still saved")
    api.post(f"/api/accounts/{account}/jobs/backup")  # must not build on the damaged blob
    api.run()
    state = api.client.get("/api/accounts").json()[0]
    assert state["last_run"]["result"] == "PARTIAL" and state["last_run"]["files"] == 3
    assert state["last_success"] == complete  # a partial run is not a success


def test_recovery_continues_past_damage(api: Api, paths: dict[str, Path], tmp_path: Path) -> None:
    account = api.account()
    api.run()
    victim = max(blobs(paths), key=lambda p: p.stat().st_size)
    data = bytearray(victim.read_bytes())
    data[-20] ^= 1
    victim.write_bytes(data)
    count, failures = export.recover(paths["archive"], api.recovery, tmp_path / "restored")
    assert count == 2 and failures == ["Fotos/clip.mp4: CryptoError"]
    files = tmp_path / "restored" / account / "files"
    assert not (files / "Fotos" / "clip.mp4").exists() and (files / "Fotos" / "bild.png").is_file()


def test_unchanged_files_are_not_rewritten(api: Api, monkeypatch: pytest.MonkeyPatch) -> None:
    account = api.account()
    api.run()

    def forbidden(*args: object) -> None:
        raise AssertionError("unchanged content was encrypted again")

    monkeypatch.setattr(crypto, "encrypt_stream", forbidden)
    api.post(f"/api/accounts/{account}/jobs/backup")
    api.run()
    assert api.client.get("/api/accounts").json()[0]["last_run"]["result"] == "COMPLETE"


def test_failed_state_write_does_not_block_later_runs(api: Api, monkeypatch: pytest.MonkeyPatch) -> None:
    account = api.account()
    scheduler = api.app.state.scheduler
    job = scheduler.jobs.get()

    def disk_full() -> None:
        raise OSError(28, "disk full")

    with monkeypatch.context() as patch:
        patch.setattr(scheduler.vault, "update", disk_full)
        with pytest.raises(OSError):
            scheduler.run_job(*job)
    assert scheduler.enqueue("backup", account)


@pytest.mark.parametrize("after_commit", [False, True])
def test_crash_around_manifest_commit(api: Api, paths: dict[str, Path], monkeypatch: pytest.MonkeyPatch,
                                      after_commit: bool) -> None:
    account = api.account()
    repo = api.app.state.vault.repository(account)
    real = fsutil.write_new

    def crash(path: Path, data: bytes) -> None:
        if after_commit:
            real(path, data)
        raise KeyboardInterrupt

    monkeypatch.setattr(fsutil, "write_new", crash)
    with pytest.raises(KeyboardInterrupt):
        run_backup(repo, paths["import"] / "export", "Test")
    monkeypatch.setattr(fsutil, "write_new", real)
    assert len(repo.snapshot_ids()) == int(after_commit)
    assert run_backup(repo, paths["import"] / "export", "Test")["status"] == "COMPLETE"
    assert repo.verify()["errors"] == []


def test_changed_file_gives_partial(api: Api, paths: dict[str, Path],
                                    monkeypatch: pytest.MonkeyPatch) -> None:
    repo = api.app.state.vault.repository(api.account())
    real = repo.add

    def change(handle, known):
        entry = real(handle, known)
        if entry["size"] == 1000:
            (paths["import"] / "export" / "GEHEIM-Dateiname.txt").write_bytes(b"changed")
        return entry

    monkeypatch.setattr(repo, "add", change)
    result = run_backup(repo, paths["import"] / "export", "Test")
    assert result["status"] == "PARTIAL" and result["files"] == 2


def test_missing_source_is_not_success(api: Api, paths: dict[str, Path]) -> None:
    api.account()
    shutil.rmtree(paths["import"] / "export")
    api.run()
    state = api.client.get("/api/accounts").json()[0]
    assert state["last_run"]["result"] == "FAILED" and state["last_success"] is None


def test_no_backup_before_recovery_key_confirmed(paths: dict[str, Path]) -> None:
    api = Api(paths)
    code = (paths["secrets"] / "setup-code.txt").read_text()
    done = api.post("/api/setup", {"code": code, "username": "a", "password": "x" * 12}).json()
    api.csrf = done["csrf"]
    account = api.account()
    api.app.state.scheduler.tick()
    assert api.app.state.scheduler.jobs.empty()
    assert api.post(f"/api/accounts/{account}/jobs/backup").status_code == 409


def test_schedule_catches_up() -> None:
    zone, at = ZoneInfo("Europe/Berlin"), time(2, 0)
    now = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)
    account = {"last_attempt": None, "last_run": None}
    assert is_due(account, now, at, zone)
    account["last_attempt"] = (now - timedelta(hours=2)).isoformat()
    assert not is_due(account, now, at, zone)
    account["last_attempt"] = (now - timedelta(days=3)).isoformat()  # NAS was off
    assert is_due(account, now, at, zone)
    account["last_run"] = {"result": "FAILED", "finished": (now - timedelta(minutes=5)).isoformat()}
    assert not is_due(account, now, at, zone)


def test_safe_export_names() -> None:
    names = export.mapping(["../../etc/passwd", "a/CON.txt", "A.txt", "a.txt", "x:y?. "])
    assert all(".." not in n.split("/") and ":" not in n and not n.startswith("/") for n in names.values())
    assert len({n.casefold() for n in names.values()}) == len(names)


def test_zip_and_range(api: Api) -> None:
    account = api.account()
    api.run()
    snapshot = api.client.get(f"/api/accounts/{account}/snapshots").json()[0]["id"]
    base = f"/api/accounts/{account}/snapshots/{snapshot}"
    archive = zipfile.ZipFile(io.BytesIO(api.client.get(base + "/zip", params={"folder": "Fotos"}).content))
    assert sorted(archive.namelist()) == ["Fotos/bild.png", "Fotos/clip.mp4"] and archive.testzip() is None
    part = api.client.get(base + "/content", params={"path": "Fotos/clip.mp4"},
                          headers={"Range": "bytes=1048570-1048580"})
    assert part.status_code == 206 and part.content == (bytes(range(256)) * 10_000)[1048570:1048581]
    bad = api.client.get(base + "/content", params={"path": "Fotos/clip.mp4"},
                         headers={"Range": "bytes=99999999-"})
    assert bad.status_code == 416
    text = api.client.get(base + "/content", params={"path": "GEHEIM-Dateiname.txt"})
    assert text.headers["content-disposition"].startswith("attachment")


def test_heic_preview() -> None:
    from ibs_core import preview

    sample = (Path(__file__).parent / "fixtures" / "blue.heic").read_bytes()  # synthetic 64x48 picture
    result = preview.render(sample, 32)
    assert result is not None and result.startswith(b"\xff\xd8")
    assert preview.render(b"not an image", 32) is None


def test_caption_track_stays_in_snapshot(api: Api, paths: dict[str, Path]) -> None:
    account = api.account()
    api.run()
    root = f"/api/accounts/{account}/snapshots"
    old = api.client.get(root).json()[0]["id"]
    source = paths["import"] / "export" / "Fotos" / "clip.vtt"
    source.write_bytes(b"WEBVTT\n\n")
    api.post(f"/api/accounts/{account}/jobs/backup")
    api.run()
    new = api.client.get(root).json()[0]["id"]
    for snapshot, track in [(old, None), (new, "Fotos/clip.vtt")]:
        result = api.client.get(f"{root}/{snapshot}/items?media=true").json()
        assert next(row for row in result["files"] if row["media"] == "video")["captions"] == track
    url = f"{root}/{new}/content?path=Fotos/clip.vtt"
    assert api.client.get(url).headers["content-type"].startswith("text/vtt")
    assert api.client.get(url + "&download=true").headers["content-disposition"].startswith("attachment")
