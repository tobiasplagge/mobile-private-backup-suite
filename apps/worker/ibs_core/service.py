"""Internal API of the core process. It holds the keys and authorises every request.

It must only be reachable by the TLS gateway (internal network or loopback).
"""
import logging
import mimetypes
import os
import secrets
import shutil
import threading
import time
from collections import OrderedDict
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from datetime import time as clock
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import parse_qs, quote, urlsplit

import httpx
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Body, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from . import icloud, preview
from .backup import SourceUnavailable, resolve_source
from .crypto import CryptoError
from .export import zip_stream
from .gdrive import Drive, DriveError, ReauthRequired, authorization
from .scheduler import Scheduler
from .store import Repository
from .vault import Vault

SESSION_SECONDS = 8 * 3600
COOKIE = "__Host-ibs"
INLINE = {"image/jpeg", "image/png", "image/gif", "image/webp", "video/mp4", "video/quicktime",
          "video/webm", "audio/mpeg", "audio/mp4"}
PICTURES = (".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic", ".heif", ".tif", ".tiff", ".bmp")
MAX_PREVIEW_SOURCE = 80 * 1024**2
FLOW_SECONDS = 600
# Allowlist: nothing else of an account record ever leaves the core.
PUBLIC_FIELDS = ("name", "type", "source", "auth", "running", "last_success", "last_run", "last_verify")


class Credentials(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class Setup(BaseModel):
    code: str = Field(max_length=64)
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=12, max_length=256)


class NewUser(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=12, max_length=256)
    accounts: list[str] = []


class NewAccount(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    source: str = Field(min_length=1, max_length=400)


class GoogleStart(BaseModel):
    name: str = Field(default="", max_length=80)
    client_id: str = Field(default="", max_length=200)
    client_secret: str = Field(default="", max_length=200)
    account_id: str | None = None


class GoogleFinish(BaseModel):
    flow_id: str = Field(max_length=64)
    redirect_url: str = Field(max_length=4000)


class ICloudStart(BaseModel):
    name: str = Field(default="", max_length=80)
    apple_id: str = Field(default="", max_length=200)
    password: str = Field(min_length=1, max_length=256)
    adp: bool = False
    remember: bool = False
    account_id: str | None = None


class ICloudSms(BaseModel):
    flow_id: str = Field(max_length=64)
    phone_id: int


class ICloudFinish(BaseModel):
    flow_id: str = Field(max_length=64)
    code: str = Field(min_length=4, max_length=12)


class Throttle:
    """At most `limit` failures per key within `window` seconds."""

    def __init__(self, limit: int = 5, window: int = 300):
        self.limit, self.window = limit, window
        self.failures: dict[str, list[float]] = {}
        self.lock = threading.Lock()

    def check(self, *keys: str) -> None:
        now = time.monotonic()
        with self.lock:
            for key in keys:
                recent = [t for t in self.failures.get(key, []) if now - t < self.window]
                self.failures[key] = recent
                if len(recent) >= self.limit:
                    raise HTTPException(429, "Zu viele Fehlversuche. Bitte später erneut versuchen.")

    def fail(self, *keys: str) -> None:
        with self.lock:
            for key in keys:
                self.failures.setdefault(key, []).append(time.monotonic())


def create_app(archive: Path, state_dir: Path, secrets_dir: Path, import_root: Path,
               start_scheduler: bool = True, backup_at: clock = clock(2, 0),
               zone: str = "Europe/Berlin", drive_transport: httpx.BaseTransport | None = None,
               drive_proxy: str | None = None,
               icloud_factory: icloud.Factory | None = None) -> FastAPI:
    vault = Vault(archive, state_dir, secrets_dir)
    drive_options: dict[str, Any] = {"transport": drive_transport, "proxy": drive_proxy}

    def apple(apple_id: str, password: str | None, stored: dict[str, str] | None) -> Any:
        return icloud.Client(apple_id, password, stored, drive_proxy)

    connect: icloud.Factory = icloud_factory or apple
    scheduler = Scheduler(vault, import_root, backup_at, zone, drive_options, connect)
    logins: dict[str, dict[str, Any]] = {}
    flows: dict[str, dict[str, Any]] = {}
    hasher = PasswordHasher()
    dummy_hash = hasher.hash(secrets.token_urlsafe(16))
    throttle = Throttle()
    sessions: dict[str, dict[str, Any]] = {}
    cache: OrderedDict[tuple[str, str], dict[str, Any]] = OrderedDict()
    cache_lock = threading.Lock()
    preview_slots = threading.BoundedSemaphore(2)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if start_scheduler:
            scheduler.start()
        yield
        scheduler.stop()
        for flow in logins.values():
            flow["client"].close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.vault, app.state.scheduler = vault, scheduler

    @app.exception_handler(CryptoError)
    async def damaged(_: Request, __: CryptoError) -> JSONResponse:
        return JSONResponse({"detail": "Integritätsfehler: Daten beschädigt"}, 500)

    # --- sessions ---
    def session(request: Request) -> dict[str, Any]:
        current = sessions.get(request.cookies.get(COOKIE, ""))
        if not current or current["expires"] < time.monotonic():
            raise HTTPException(401, "Nicht angemeldet")
        if request.method not in ("GET", "HEAD") and not secrets.compare_digest(
                request.headers.get("x-csrf-token", "").encode(), current["csrf"].encode()):
            raise HTTPException(403, "CSRF-Token fehlt oder ist falsch")
        return current

    Session = Annotated[dict[str, Any], Depends(session)]

    def admin(current: Session) -> dict[str, Any]:
        if current["role"] != "admin":
            raise HTTPException(403, "Nur für Administratoren")
        return current

    Admin = Annotated[dict[str, Any], Depends(admin)]

    def login_response(response: Response, username: str, role: str) -> dict[str, str]:
        token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        sessions[token] = {"user": username, "role": role, "csrf": csrf,
                           "expires": time.monotonic() + SESSION_SECONDS}
        response.set_cookie(COOKIE, token, secure=True, httponly=True, samesite="strict",
                            max_age=SESSION_SECONDS, path="/")
        return {"user": username, "role": role, "csrf": csrf}

    def client(request: Request) -> str:
        return "ip:" + request.headers.get("x-ibs-client", "local")

    @app.get("/api/status")
    def status() -> dict[str, bool]:
        return {"set_up": bool(vault.read()["users"])}

    @app.post("/api/setup")
    def setup(body: Setup, request: Request, response: Response) -> dict[str, str]:
        throttle.check(client(request))
        with vault.update() as state:
            if state["users"]:
                raise HTTPException(409, "Bereits eingerichtet")
            expected = vault.setup_code_file.read_bytes().strip()
            if not secrets.compare_digest(body.code.strip().encode(), expected):
                throttle.fail(client(request))
                raise HTTPException(403, "Falscher Einrichtungscode")
            state["users"][body.username] = {"hash": hasher.hash(body.password), "role": "admin",
                                             "accounts": []}
        vault.setup_code_file.unlink(missing_ok=True)
        recovery = vault.new_recovery_key()
        return login_response(response, body.username, "admin") | {"recovery_key": recovery}

    @app.post("/api/login")
    def login(body: Credentials, request: Request, response: Response) -> dict[str, str]:
        keys = (client(request), "user:" + body.username)
        throttle.check(*keys)
        user = vault.read()["users"].get(body.username)
        try:
            hasher.verify(user["hash"] if user else dummy_hash, body.password)
        except VerifyMismatchError:
            user = None
        if not user:
            throttle.fail(*keys)
            raise HTTPException(401, "Anmeldung fehlgeschlagen")
        return login_response(response, body.username, user["role"])

    @app.post("/api/logout")
    def logout(request: Request, response: Response, _: Session) -> dict[str, bool]:
        sessions.pop(request.cookies.get(COOKIE, ""), None)
        response.delete_cookie(COOKIE, secure=True, path="/")
        return {"ok": True}

    @app.get("/api/session")
    def who(current: Session) -> dict[str, Any]:
        return {"remaining": max(0, int(current["expires"] - time.monotonic())),
                "user": current["user"], "role": current["role"], "csrf": current["csrf"],
                "recovery_confirmed": vault.read()["recovery_confirmed"]}

    @app.post("/api/session/extend")
    def extend(request: Request, response: Response, current: Session) -> dict[str, int]:
        current["expires"] = time.monotonic() + SESSION_SECONDS
        response.set_cookie(COOKIE, request.cookies[COOKIE], secure=True, httponly=True,
                            samesite="strict", max_age=SESSION_SECONDS, path="/")
        return {"remaining": SESSION_SECONDS}

    @app.get("/api/storage")
    def storage(_: Admin) -> dict[str, int]:
        try:
            usage = shutil.disk_usage(archive)
        except OSError as exc:
            raise HTTPException(503, "Archiv-Volume nicht erreichbar") from exc
        return {"total": usage.total, "free": usage.free, "used": usage.used}

    @app.post("/api/recovery/new")
    def recovery_new(_: Admin) -> dict[str, str]:
        try:
            return {"recovery_key": vault.new_recovery_key()}
        except PermissionError as exc:
            raise HTTPException(409, "Recovery-Key ist bereits bestätigt") from exc

    @app.post("/api/recovery/confirm")
    def recovery_confirm(_: Admin, value: Annotated[str, Body(embed=True)]) -> dict[str, bool]:
        if not vault.confirm_recovery(value):
            raise HTTPException(400, "Die Zeichen stimmen nicht")
        scheduler.tick()
        return {"ok": True}

    @app.post("/api/users")
    def add_user(body: NewUser, _: Admin) -> dict[str, bool]:
        with vault.update() as state:
            if body.username in state["users"]:
                raise HTTPException(409, "Benutzer existiert bereits")
            state["users"][body.username] = {"hash": hasher.hash(body.password), "role": "viewer",
                                             "accounts": body.accounts}
        return {"ok": True}

    # --- accounts and jobs ---
    def allowed(current: dict[str, Any], account_id: str) -> dict[str, Any]:
        state = vault.read()
        account = state["accounts"].get(account_id)
        user = state["users"].get(current["user"], {})
        if not account or (current["role"] != "admin" and account_id not in user.get("accounts", [])):
            raise HTTPException(404, "Nicht gefunden")  # do not reveal foreign accounts
        result: dict[str, Any] = account
        return result

    @app.get("/api/sources")
    def sources(_: Admin) -> list[str]:
        if not import_root.is_dir():
            return []
        return sorted(p.name for p in import_root.iterdir() if p.is_dir() and not p.is_symlink())

    @app.get("/api/accounts")
    def accounts(current: Session) -> list[dict[str, Any]]:
        state = vault.read()
        visible = state["users"].get(current["user"], {}).get("accounts", [])
        def options(key: str) -> dict[str, bool]:  # booleans only, so a new login can keep them
            stored = state.get("credentials", {}).get(key, {})
            if state["accounts"][key].get("type") != "icloud":
                return {}
            return {"adp": bool(stored.get("adp")), "remember": "password" in stored}

        return [{f: account.get(f) for f in PUBLIC_FIELDS} | options(key)
                | {"type": account.get("type", "folder"), "id": key} | scheduler.activity(key)
                for key, account in state["accounts"].items()
                if current["role"] == "admin" or key in visible]

    @app.post("/api/accounts")
    def add_account(body: NewAccount, _: Admin) -> dict[str, str]:
        try:
            resolve_source(import_root, body.source)
        except SourceUnavailable as exc:
            raise HTTPException(400, "Quellordner nicht gefunden") from exc
        account_id = vault.create_account(body.name, body.source)
        scheduler.tick()
        return {"id": account_id}

    # --- Google Drive login (PKCE; the user pastes the redirect address) ---
    @app.post("/api/google/start")
    def google_start(body: GoogleStart, current: Admin) -> dict[str, Any]:
        state = vault.read()
        if not state["recovery_confirmed"]:
            raise HTTPException(409, "Zuerst den Recovery-Key bestätigen")
        client_id, client_secret = body.client_id.strip(), body.client_secret.strip()
        if body.account_id:
            if allowed(current, body.account_id).get("type") != "gdrive":
                raise HTTPException(400, "Kein Google-Drive-Konto")
            stored = state["credentials"][body.account_id]
            client_id = client_id or stored["client_id"]
            client_secret = client_secret or stored["client_secret"]
        elif not body.name.strip():
            raise HTTPException(400, "Name fehlt")
        if not client_id or not client_secret:
            raise HTTPException(400, "Client-ID und Client-Secret fehlen")
        url, verifier, oauth_state = authorization(client_id)
        for key in [k for k, f in flows.items() if f["expires"] < time.monotonic()]:
            del flows[key]
        flow_id = secrets.token_urlsafe(24)
        flows[flow_id] = {"name": body.name.strip(), "account_id": body.account_id, "verifier": verifier,
                          "state": oauth_state, "session": current["csrf"],
                          "credentials": {"client_id": client_id, "client_secret": client_secret},
                          "expires": time.monotonic() + FLOW_SECONDS}
        return {"flow_id": flow_id, "auth_url": url, "remaining": FLOW_SECONDS}

    @app.post("/api/google/extend")
    def extend_google(current: Admin, flow_id: Annotated[str, Body(embed=True)]) -> dict[str, int]:
        flow = flows.get(flow_id)
        now = time.monotonic()
        if not flow or flow["session"] != current["csrf"] or flow["expires"] <= now:
            raise HTTPException(400, "Anmeldung abgelaufen. Bitte neu beginnen.")
        flow["expires"] = now + FLOW_SECONDS
        return {"remaining": FLOW_SECONDS}

    @app.post("/api/google/finish")
    def google_finish(body: GoogleFinish, current: Admin) -> dict[str, str]:
        flow = flows.get(body.flow_id)
        if not flow or flow["session"] != current["csrf"] or flow["expires"] < time.monotonic():
            raise HTTPException(400, "Anmeldung abgelaufen. Bitte neu beginnen.")
        query = parse_qs(urlsplit(body.redirect_url.strip()).query)
        code, returned = query.get("code", [""])[0], query.get("state", [""])[0]
        if not code or not secrets.compare_digest(returned.encode(), flow["state"].encode()):
            raise HTTPException(400, "Die Adresse passt nicht zu dieser Anmeldung")
        if flows.pop(body.flow_id, None) is None:  # single use
            raise HTTPException(400, "Anmeldung abgelaufen. Bitte neu beginnen.")
        drive = Drive(flow["credentials"], **drive_options)
        try:
            drive.exchange(code, flow["verifier"])
            user_id = drive.user_id()
        except ReauthRequired as exc:
            raise HTTPException(400, "Google hat die Anmeldung abgelehnt") from exc
        except (DriveError, httpx.HTTPError) as exc:
            raise HTTPException(400, f"Anmeldung bei Google fehlgeschlagen ({type(exc).__name__})") from exc
        finally:
            drive.close()
        credentials = drive.credentials | {"user_id": user_id}
        account_id = flow["account_id"]
        if account_id:
            with vault.update() as state:
                if state["credentials"][account_id]["user_id"] != user_id:
                    raise HTTPException(409, "Das ist ein anderes Google-Konto als bisher")
                state["credentials"][account_id] = credentials
                state["accounts"][account_id] |= {"auth": "READY", "last_attempt": None, "last_run": None}
        else:
            account_id = vault.create_account(flow["name"], "Google Drive", "gdrive", credentials)
        scheduler.tick()
        return {"id": account_id}

    # --- iCloud Photos login (password, then a code; only the session is stored) ---
    def drop_logins(everything_older_than: float) -> None:
        for key in [k for k, f in logins.items() if f["expires"] < everything_older_than]:
            flow = logins.pop(key, None)
            if flow:
                flow["client"].close()

    def pending(flow_id: str, current: dict[str, Any]) -> dict[str, Any]:
        drop_logins(time.monotonic())
        flow = logins.get(flow_id)
        if not flow or flow["session"] != current["csrf"]:
            raise HTTPException(400, "Anmeldung abgelaufen. Bitte neu beginnen.")
        return flow

    def apple_error(exc: Exception) -> HTTPException:
        if isinstance(exc, ImportError):
            return HTTPException(503, "Die iCloud-Bibliothek fehlt in dieser Installation")
        if isinstance(exc, icloud.ICloudError):
            return HTTPException(400, str(exc))
        detail = " ".join(filter(None, (type(exc).__name__, icloud.error_code(exc))))
        return HTTPException(400, f"Anmeldung bei Apple fehlgeschlagen ({detail})")

    def store_login(flow: dict[str, Any]) -> dict[str, str]:
        client = flow["client"]
        try:
            credentials: dict[str, Any] = {"apple_id": flow["apple_id"], "adp": flow["adp"],
                                           "session": client.session_files()}
        finally:
            client.close()
        if flow["password"]:
            credentials["password"] = flow["password"]
        account_id: str | None = flow["account_id"]
        if account_id:
            with vault.update() as state:
                state["credentials"][account_id] = credentials
                state["accounts"][account_id] |= {"auth": "READY", "last_attempt": None, "last_run": None}
        else:
            account_id = vault.create_account(flow["name"], "iCloud Fotos", "icloud", credentials)
        scheduler.tick()
        return {"id": account_id}

    @app.post("/api/icloud/start")
    def icloud_start(body: ICloudStart, current: Admin) -> dict[str, Any]:
        state = vault.read()
        if not state["recovery_confirmed"]:
            raise HTTPException(409, "Zuerst den Recovery-Key bestätigen")
        apple_id, stored = body.apple_id.strip(), None
        if body.account_id:
            if allowed(current, body.account_id).get("type") != "icloud":
                raise HTTPException(400, "Kein iCloud-Konto")
            apple_id = state["credentials"][body.account_id]["apple_id"]  # never switch the account
        elif not body.name.strip():
            raise HTTPException(400, "Name fehlt")
        if "@" not in apple_id:
            raise HTTPException(400, "Apple-ID fehlt")
        key = "icloud:" + apple_id.casefold()
        throttle.check(key)  # repeated failures can lock the Apple account
        drop_logins(time.monotonic())
        try:
            client = connect(apple_id, body.password, stored)
        except ReauthRequired as exc:
            throttle.fail(key)
            code = icloud.error_code(exc.__cause__)
            raise HTTPException(400, "Apple hat die Anmeldung abgelehnt. Passwort prüfen und nicht "
                                     "oft hintereinander wiederholen."
                                     + (f" (Code {code})" if code else "")) from exc
        except Exception as exc:
            throttle.fail(key)
            raise apple_error(exc) from exc
        flow = {"client": client, "apple_id": apple_id, "name": body.name.strip(), "adp": body.adp,
                "password": body.password if body.remember else None, "account_id": body.account_id,
                "session": current["csrf"], "expires": time.monotonic() + FLOW_SECONDS, "tries": 0}
        try:
            if not client.needs_code():
                return store_login(flow)
            phones = client.phones()
            client.push_code()
        except Exception as exc:
            client.close()
            raise apple_error(exc) from exc
        flow_id = secrets.token_urlsafe(24)
        logins[flow_id] = flow
        return {"flow_id": flow_id, "phones": phones, "remaining": FLOW_SECONDS}

    @app.post("/api/icloud/sms")
    def icloud_sms(body: ICloudSms, current: Admin) -> dict[str, bool]:
        flow = pending(body.flow_id, current)
        try:
            flow["client"].send_sms(body.phone_id)
        except Exception as exc:
            raise apple_error(exc) from exc
        flow["phone_id"] = body.phone_id
        return {"ok": True}

    @app.post("/api/icloud/extend")
    def extend_icloud(current: Admin, flow_id: Annotated[str, Body(embed=True)]) -> dict[str, int]:
        pending(flow_id, current)["expires"] = time.monotonic() + FLOW_SECONDS
        return {"remaining": FLOW_SECONDS}

    @app.post("/api/icloud/finish")
    def icloud_finish(body: ICloudFinish, current: Admin) -> dict[str, str]:
        flow = pending(body.flow_id, current)
        flow["tries"] += 1
        try:
            flow["client"].verify_code(body.code.strip(), flow.get("phone_id"))
        except icloud.CodeRejected as exc:
            if flow["tries"] >= 3:
                logins.pop(body.flow_id)["client"].close()
                raise HTTPException(400, "Dreimal falsch. Bitte neu beginnen.") from exc
            raise HTTPException(400, "Der Code ist falsch") from exc
        except Exception as exc:
            logins.pop(body.flow_id)["client"].close()
            raise apple_error(exc) from exc
        logins.pop(body.flow_id, None)
        return store_login(flow)

    @app.post("/api/accounts/{account_id}/jobs/{kind}")
    def start_job(account_id: str, kind: str, current: Admin) -> dict[str, bool]:
        allowed(current, account_id)
        if kind not in ("backup", "verify"):
            raise HTTPException(404, "Unbekannter Auftrag")
        if not vault.read()["recovery_confirmed"]:
            raise HTTPException(409, "Zuerst den Recovery-Key bestätigen")
        return {"queued": scheduler.enqueue(kind, account_id)}

    # --- archive ---
    def load(current: dict[str, Any], account_id: str, snapshot_id: str) -> tuple[Repository, dict[str, Any]]:
        allowed(current, account_id)
        repo = vault.repository(account_id)
        with cache_lock:
            manifest = cache.get((account_id, snapshot_id))
        if manifest is None:
            try:
                manifest = repo.manifest(snapshot_id)
            except KeyError as exc:
                raise HTTPException(404, "Sicherungsstand nicht gefunden") from exc
            with cache_lock:
                cache[(account_id, snapshot_id)] = manifest
                while len(cache) > 4:
                    cache.popitem(last=False)
        return repo, manifest

    def find(manifest: dict[str, Any], path: str) -> dict[str, Any]:
        for entry in manifest["entries"]:
            if entry["path"] == path:
                result: dict[str, Any] = entry
                return result
        raise HTTPException(404, "Datei nicht gefunden")

    def brief(entry: dict[str, Any]) -> dict[str, Any]:
        kind = mimetypes.guess_type(entry["path"])[0] or ""
        media = ("image" if entry["path"].lower().endswith(PICTURES)
                 else "video" if kind.startswith("video/") else "file")
        return {"path": entry["path"], "size": entry["size"], "mtime": entry["mtime_ns"] // 10**9,
                "media": media}

    def below(manifest: dict[str, Any], folder: str) -> list[dict[str, Any]]:
        prefix = folder + "/" if folder else ""
        return [e for e in manifest["entries"] if e["path"].startswith(prefix)]

    @app.get("/api/accounts/{account_id}/snapshots")
    def snapshots(account_id: str, current: Session) -> list[dict[str, Any]]:
        allowed(current, account_id)
        result = []
        for snapshot_id in reversed(vault.repository(account_id).snapshot_ids()):
            _, m = load(current, account_id, snapshot_id)
            result.append({"id": snapshot_id, "finished": m["finished"], "status": m["status"],
                           "files": len(m["entries"]), "size": sum(e["size"] for e in m["entries"]),
                           "errors": m["errors"][:100], "skipped": m.get("skipped", [])[:100]})
        return result

    @app.get("/api/accounts/{account_id}/snapshots/{snapshot_id}/items")
    def items(account_id: str, snapshot_id: str, current: Session, folder: str = "",
              search: str = "", media: bool = False, offset: int = 0) -> dict[str, Any]:
        _, manifest = load(current, account_id, snapshot_id)
        folders: list[str] = []
        if search or media:
            needle = search.casefold()
            found = [e for e in below(manifest, folder) if needle in e["path"].casefold()]
        else:
            prefix = folder + "/" if folder else ""
            found = [e for e in below(manifest, folder) if "/" not in e["path"][len(prefix):]]
            folders = sorted(d for d in manifest["dirs"]
                             if d.startswith(prefix) and "/" not in d[len(prefix):])
        rows = [brief(e) for e in sorted(found, key=lambda e: e["path"].casefold())]
        if media:
            rows = [r for r in rows if r["media"] != "file"]
        start = max(offset, 0)
        page = rows[start:start + 200]
        tracks = {e["path"] for e in manifest["entries"]
                  if e["path"].endswith(".vtt") and e["size"] <= 2 * 1024**2}
        for row in page:
            if row["media"] == "video":
                path = row["path"]
                candidates = [path + ".vtt", path.rsplit(".", 1)[0] + ".vtt"]
                row["captions"] = next((p for p in candidates if p in tracks), None)
        return {"folders": folders, "files": page, "total": len(rows)}

    @app.get("/api/accounts/{account_id}/versions")
    def versions(account_id: str, path: str, current: Session) -> list[dict[str, Any]]:
        allowed(current, account_id)
        result: list[dict[str, Any]] = []
        previous = None
        for snapshot_id in vault.repository(account_id).snapshot_ids():
            _, manifest = load(current, account_id, snapshot_id)
            entry = next((e for e in manifest["entries"] if e["path"] == path), None)
            if entry and entry["sha256"] != previous:
                result.append({"snapshot": snapshot_id, "finished": manifest["finished"],
                               "size": entry["size"], "sha256": entry["sha256"]})
            previous = entry["sha256"] if entry else None
        return result[::-1]

    @app.get("/api/accounts/{account_id}/compare")
    def compare(account_id: str, old: str, new: str, current: Session) -> dict[str, Any]:
        _, first = load(current, account_id, old)
        _, second = load(current, account_id, new)
        a = {e["path"]: e["sha256"] for e in first["entries"]}
        b = {e["path"]: e["sha256"] for e in second["entries"]}
        # "missing" is not "deleted": a partial snapshot may simply lack the file.
        lists = {"added": sorted(b.keys() - a.keys()), "missing": sorted(a.keys() - b.keys()),
                 "changed": sorted(p for p in a.keys() & b.keys() if a[p] != b[p])}
        return {k: v[:500] for k, v in lists.items()} | {
            "counts": {k: len(v) for k, v in lists.items()},
            "partial": "PARTIAL" in (first["status"], second["status"])}

    def disposition(name: str, inline: bool) -> str:
        return f"{'inline' if inline else 'attachment'}; filename*=UTF-8''{quote(name, safe='')}"

    @app.get("/api/accounts/{account_id}/snapshots/{snapshot_id}/content")
    def content(account_id: str, snapshot_id: str, path: str, request: Request, current: Session,
                download: bool = False) -> Response:
        repo, manifest = load(current, account_id, snapshot_id)
        entry = find(manifest, path)
        size = entry["size"]
        kind = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if path.endswith(".vtt") and size <= 2 * 1024**2:
            kind = "text/vtt"
        inline = not download and (kind in INLINE or (kind == "text/vtt" and size <= 2 * 1024**2))
        headers = {"Accept-Ranges": "bytes",
                   "Content-Disposition": disposition(path.rsplit("/", 1)[-1], inline),
                   "Content-Security-Policy": "sandbox; default-src 'none'"}
        start, end, code = 0, size, 200
        wanted = request.headers.get("range", "")
        if wanted.startswith("bytes=") and "," not in wanted:
            first, _, last = wanted[6:].partition("-")
            try:
                if first:
                    start, end = int(first), min(int(last) + 1, size) if last else size
                else:
                    start = max(size - int(last), 0)
            except ValueError:
                raise HTTPException(416, "Ungültiger Bereich") from None
            if not 0 <= start < end:
                raise HTTPException(416, "Ungültiger Bereich")
            code = 206
            headers["Content-Range"] = f"bytes {start}-{end - 1}/{size}"
        headers["Content-Length"] = str(end - start)
        body = repo.read(entry, start, end)
        first_part = next(body)  # fail with an error status before sending headers

        def stream() -> Iterator[bytes]:
            yield first_part
            yield from body

        return StreamingResponse(stream(), code, headers, media_type=kind if inline else
                                 "application/octet-stream")

    @app.get("/api/accounts/{account_id}/snapshots/{snapshot_id}/preview")
    def picture(account_id: str, snapshot_id: str, path: str, current: Session,
                large: bool = False) -> Response:
        repo, manifest = load(current, account_id, snapshot_id)
        entry = find(manifest, path)
        label = "large" if large else "thumb"
        data = repo.load_preview(entry, label)
        if data is None:
            if not path.lower().endswith(PICTURES) or entry["size"] > MAX_PREVIEW_SOURCE:
                raise HTTPException(415, "Keine Vorschau möglich")
            with preview_slots:
                data = preview.render(b"".join(repo.read(entry)), 2048 if large else 320)
            if data is None:
                raise HTTPException(415, "Keine Vorschau möglich")
            repo.save_preview(entry, label, data)
        return Response(data, media_type="image/jpeg")

    @app.get("/api/accounts/{account_id}/snapshots/{snapshot_id}/zip")
    def download_zip(account_id: str, snapshot_id: str, current: Session, folder: str = "") -> Response:
        repo, manifest = load(current, account_id, snapshot_id)
        return StreamingResponse(zip_stream(repo, below(manifest, folder)), media_type="application/zip",
                                 headers={"Content-Disposition": disposition("sicherung.zip", False)})

    return app


def main() -> None:
    import uvicorn

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    for noisy in ("httpx", "httpcore"):  # they log full URLs including file names
        logging.getLogger(noisy).setLevel(logging.WARNING)
    env = os.environ.get
    data = Path(env("IBS_DATA", "data"))
    hour, minute = env("IBS_BACKUP_TIME", "02:00").split(":")
    app = create_app(
        Path(env("IBS_ARCHIVE", str(data / "archive"))), Path(env("IBS_STATE", str(data / "state"))),
        Path(env("IBS_SECRETS", str(data / "secrets"))), Path(env("IBS_IMPORT", str(data / "import"))),
        backup_at=clock(int(hour), int(minute)), zone=env("IBS_TIMEZONE", "Europe/Berlin"),
        drive_proxy=env("IBS_EGRESS_PROXY") or None)
    # Access logs would contain file names, therefore they stay off.
    uvicorn.run(app, host=env("IBS_CORE_HOST", "127.0.0.1"), port=int(env("IBS_CORE_PORT", "8081")),
                access_log=False)


if __name__ == "__main__":
    main()
