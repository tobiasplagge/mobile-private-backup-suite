"""Read-only Google Drive source (ADR-0005).

Only two kinds of requests exist: POST to the token endpoint and GET on a few fixed Drive
paths. The requested scope is drive.readonly, so Google rejects changes as well.
"""
import base64
import hashlib
import json
import re
import secrets
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlencode

import httpx

from .crypto import CryptoError
from .store import Entry, Repository

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105 - a URL, not a secret
API = "https://www.googleapis.com/drive/v3"
SCOPE = "https://www.googleapis.com/auth/drive.readonly"
REDIRECT_URI = "http://127.0.0.1:53682/"  # nothing listens there; the user copies the address
ALLOWED_PATH = re.compile(r"/about|/files|/files/[A-Za-z0-9_-]+|/files/[A-Za-z0-9_-]+/export")
FOLDER = "application/vnd.google-apps.folder"
NATIVE = "application/vnd.google-apps."
OFFICE = "application/vnd.openxmlformats-officedocument."
EXPORTS = {
    NATIVE + "document": (OFFICE + "wordprocessingml.document", ".docx"),
    NATIVE + "spreadsheet": (OFFICE + "spreadsheetml.sheet", ".xlsx"),
    NATIVE + "presentation": (OFFICE + "presentationml.presentation", ".pptx"),
    NATIVE + "drawing": ("image/png", ".png"),
}
FIELDS = ("nextPageToken,incompleteSearch,files(id,name,mimeType,parents,size,md5Checksum,sha256Checksum,"
          "version,modifiedTime,createdTime,trashed,ownedByMe,driveId,description,starred,"
          "capabilities/canDownload)")
ATTEMPTS = 6
FILE_ATTEMPTS = 3


class ReauthRequired(Exception):
    """The stored login no longer works; the user has to connect again."""


class DriveError(Exception):
    pass


def authorization(client_id: str) -> tuple[str, str, str]:
    """Return (URL for the browser, PKCE verifier, state)."""
    verifier, state = secrets.token_urlsafe(64), secrets.token_urlsafe(24)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    query = {"client_id": client_id, "redirect_uri": REDIRECT_URI, "response_type": "code",
             "scope": SCOPE, "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
             "access_type": "offline", "prompt": "consent"}
    return f"{AUTH_URL}?{urlencode(query)}", verifier, state


class Drive:
    def __init__(self, credentials: dict[str, str], transport: httpx.BaseTransport | None = None,
                 proxy: str | None = None, sleep: Callable[[float], None] = time.sleep):
        self.credentials, self.sleep = credentials, sleep
        self.client = httpx.Client(transport=transport, proxy=proxy, follow_redirects=False,
                                   trust_env=False, timeout=httpx.Timeout(30, read=300))
        self.access = ""

    def close(self) -> None:
        self.client.close()

    def _token(self, data: dict[str, str]) -> dict[str, Any]:
        data = data | {"client_id": self.credentials["client_id"],
                       "client_secret": self.credentials["client_secret"]}
        response = self.client.post(TOKEN_URL, data=data)
        if response.status_code == 200:
            result: dict[str, Any] = response.json()
            return result
        if response.status_code in (400, 401):
            raise ReauthRequired
        raise DriveError(f"token endpoint returned {response.status_code}")

    def exchange(self, code: str, verifier: str) -> None:
        result = self._token({"grant_type": "authorization_code", "code": code,
                              "code_verifier": verifier, "redirect_uri": REDIRECT_URI})
        if set(result.get("scope", "").split()) != {SCOPE}:
            raise DriveError("Google did not grant exactly the read-only scope")
        if not result.get("refresh_token"):
            raise DriveError("Google returned no refresh token")
        self.credentials["refresh_token"] = result["refresh_token"]
        self.access = result["access_token"]

    def _refresh(self) -> None:
        self.access = self._token({"grant_type": "refresh_token",
                                   "refresh_token": self.credentials["refresh_token"]})["access_token"]

    @contextmanager
    def get(self, path: str, params: dict[str, Any]) -> Iterator[httpx.Response]:
        if not ALLOWED_PATH.fullmatch(path):
            raise DriveError("request is not on the read-only allowlist")
        if not self.access:
            self._refresh()
        refreshed = False
        for attempt in range(ATTEMPTS):
            request = self.client.build_request("GET", API + path, params=params,
                                                headers={"authorization": f"Bearer {self.access}"})
            try:
                response = self.client.send(request, stream=True)
                if response.status_code != 200:
                    response.read()
                    response.close()
            except httpx.TransportError:
                if attempt == ATTEMPTS - 1:
                    raise
                self.sleep(min(2.0**attempt, 120.0))
                continue
            code = response.status_code
            if code == 200:
                try:
                    yield response
                finally:
                    response.close()
                return
            if code == 401 and not refreshed:
                self._refresh()
                refreshed = True
                continue
            limited = code == 403 and "ratelimit" in response.text.lower()
            if (code == 429 or code >= 500 or limited) and attempt < ATTEMPTS - 1:
                wait = response.headers.get("retry-after", "")
                self.sleep(min(float(wait) if wait.isdigit() else 2.0**attempt, 120.0))
                continue
            if "exportSizeLimitExceeded" in response.text:
                raise DriveError("export exceeds Google's 10 MB limit")
            raise DriveError(f"Drive returned {code}")
        raise DriveError("Drive request failed")

    def json(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        with self.get(path, params) as response:
            result: dict[str, Any] = json.loads(response.read())
            return result

    def user_id(self) -> str:
        return str(self.json("/about", {"fields": "user(permissionId)"})["user"]["permissionId"])

    def inventory(self) -> list[dict[str, Any]]:
        """All items of the user corpus. Any failed or incomplete page aborts the run."""
        items: list[dict[str, Any]] = []
        token = ""
        while True:
            params = {"pageSize": 1000, "corpora": "user", "fields": FIELDS}
            page = self.json("/files", params | ({"pageToken": token} if token else {}))
            if page.get("incompleteSearch"):
                raise DriveError("Google reported an incomplete listing")
            items += page["files"]
            token = page.get("nextPageToken", "")
            if not token:
                return items


def _component(name: str) -> str:
    name = name.replace("/", "\u2215").replace("\x00", "_")
    return "_" if name in ("", ".", "..") else name


def layout(items: list[dict[str, Any]], root_id: str) -> tuple[list[tuple[str, dict[str, Any]]], list[str]]:
    """Unique, stable paths for My Drive. Returns (path, item) pairs and skipped names."""
    by_id = {i["id"]: i for i in items}
    paths: dict[str, str | None] = {}
    used: set[str] = set()

    def path_of(item: dict[str, Any], seen: frozenset[str]) -> str | None:
        if item["id"] in paths:
            return paths[item["id"]]
        parent_id = next(iter(item.get("parents", [])), "")
        parent = by_id.get(parent_id)
        prefix: str | None
        if parent_id == root_id:
            prefix = ""
        elif parent and parent_id not in seen:
            base = path_of(parent, seen | {item["id"]})
            prefix = None if base is None else base + "/"
        else:
            prefix = "_Ohne Ordner/" if item.get("ownedByMe") else None
        result = None
        trash = "_Papierkorb/" if item.get("trashed") else ""
        if prefix is not None and not item.get("driveId"):
            name = _component(item["name"]) + EXPORTS.get(item["mimeType"], ("", ""))[1]
            stem, dot, suffix = name.rpartition(".")
            if not stem:
                stem, dot, suffix = name, "", ""
            result = prefix + name
            if trash + result in used:
                result = f"{prefix}{stem} ({item['id'][:6]}){dot}{suffix}"
            if trash + result in used:
                result = f"{prefix}{stem} ({item['id']}){dot}{suffix}"
            used.add(trash + result)
        paths[item["id"]] = result
        return result

    placed, skipped = [], []
    # Oldest first: it keeps the plain name, later duplicates get their ID as suffix.
    for item in sorted(items, key=lambda i: (i.get("createdTime", ""), i["id"])):
        path = path_of(item, frozenset())
        if path is None:
            skipped.append(f"{item['name']}: außerhalb von Meine Ablage (geteilt)")
        else:
            if item.get("trashed"):
                path = "_Papierkorb/" + path
            placed.append((path, item))
    return placed, skipped


class _Hashed:
    """Passes chunks through while computing Google's checksums."""

    def __init__(self, chunks: Iterator[bytes]):
        self.chunks = chunks
        self.sha256, self.md5 = hashlib.sha256(), hashlib.md5(usedforsecurity=False)

    def __iter__(self) -> Iterator[bytes]:
        for chunk in self.chunks:
            self.sha256.update(chunk)
            self.md5.update(chunk)
            yield chunk


def _download(drive: Drive, repo: Repository, item: dict[str, Any], old: Entry | None,
              known: dict[str, Entry]) -> Entry:
    file_id, export = item["id"], EXPORTS.get(item["mimeType"])
    if export:
        # Exports are not byte-stable: reuse the stored one while the document is unchanged.
        if old and old["remote"]["modified"] == item.get("modifiedTime"):
            repo.check(old)
            return {k: old[k] for k in ("blob", "salt", "sha256", "cipher_sha256", "size")}
        with drive.get(f"/files/{file_id}/export", {"mimeType": export[0]}) as response:
            return repo.add_stream(response.iter_bytes(), known)
    if not item.get("capabilities", {}).get("canDownload", True):
        raise DriveError("download is not permitted")
    sha256, md5, size = item.get("sha256Checksum"), item.get("md5Checksum"), int(item.get("size", -1))
    if sha256:
        stored = repo.reference(sha256, size, known)
        if stored:
            return stored
    with drive.get(f"/files/{file_id}", {"alt": "media"}) as response:
        hashed = _Hashed(response.iter_bytes())
        entry = repo.add_stream(hashed, known)
    if ((sha256 and hashed.sha256.hexdigest() != sha256) or (md5 and hashed.md5.hexdigest() != md5)
            or (size >= 0 and entry["size"] != size)):
        raise DriveError("content does not match Google's checksum")
    return entry


def _with_retries(drive: Drive, repo: Repository, item: dict[str, Any], old: Entry | None,
                  known: dict[str, Entry]) -> Entry:
    """Repeat a file whose transfer broke off; the partial staging file is already gone."""
    for attempt in range(FILE_ATTEMPTS - 1):
        try:
            return _download(drive, repo, item, old, known)
        except httpx.TransportError:
            drive.sleep(2.0**attempt)
    return _download(drive, repo, item, old, known)


def run_drive_backup(repo: Repository, drive: Drive, account_name: str) -> dict[str, Any]:
    started = datetime.now(timezone.utc).isoformat()
    errors: list[dict[str, str]] = []
    previous: dict[str, Entry] = {}
    known: dict[str, Entry] = {}
    ids = repo.snapshot_ids()
    if ids:
        try:
            for old in repo.manifest(ids[-1])["entries"]:
                previous[old["remote"]["id"]] = old
                known[old["sha256"]] = old
        except CryptoError:
            errors.append({"path": "", "error": "previous manifest is damaged"})
    root_id = drive.json("/files/root", {"fields": "id"})["id"]
    placed, skipped = layout(drive.inventory(), root_id)
    entries: list[Entry] = []
    dirs: list[str] = []
    for path, item in placed:
        mime = item["mimeType"]
        if mime == FOLDER:
            dirs.append(path)
            continue
        if mime.startswith(NATIVE) and mime not in EXPORTS:
            skipped.append(f"{path}: {mime.removeprefix(NATIVE)} ist nicht exportierbar")
            continue
        try:
            content = _with_retries(drive, repo, item, previous.get(item["id"]), known)
        except httpx.TransportError:
            raise  # no network: fail the run (retried hourly) instead of committing a hollow snapshot
        except (DriveError, CryptoError, httpx.HTTPError) as exc:
            reason = str(exc) if isinstance(exc, DriveError) else type(exc).__name__
            errors.append({"path": path, "error": reason})
            continue
        except OSError as exc:
            if exc.errno == 28:  # disk full: abort, never report success
                raise
            errors.append({"path": path, "error": type(exc).__name__})
            continue
        modified = item.get("modifiedTime", "1970-01-01T00:00:00Z")
        remote = {"id": item["id"], "name": item["name"], "mime": mime, "modified": item.get("modifiedTime"),
                  "created": item.get("createdTime"), "version": item.get("version"),
                  "trashed": bool(item.get("trashed")), "starred": bool(item.get("starred")),
                  "description": item.get("description", ""), "exported": mime in EXPORTS}
        entries.append(content | {"path": path, "remote": remote,
                                  "mtime_ns": int(datetime.fromisoformat(modified).timestamp() * 10**9)})
        repo.progress(content["size"])
    manifest = {"account_name": account_name, "source": "google-drive", "started": started,
                "finished": datetime.now(timezone.utc).isoformat(),
                "status": "PARTIAL" if errors else "COMPLETE", "entries": entries, "dirs": dirs,
                "errors": errors, "skipped": skipped}
    snapshot_id = repo.commit_manifest(manifest)
    return {"snapshot": snapshot_id, "status": manifest["status"], "files": len(entries),
            "errors": len(errors), "skipped": len(skipped)}
