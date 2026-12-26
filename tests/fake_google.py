"""Simulated Google endpoints for tests. All credentials here are made up."""
import hashlib
from typing import Any
from urllib.parse import parse_qs

import httpx
from ibs_core import gdrive

CLIENT_ID, CLIENT_SECRET = "fake-client-id", "CANARY-client-secret"
REFRESH, ACCESS = "CANARY-refresh-token", "CANARY-access-token"


class FakeGoogle:
    def __init__(self) -> None:
        self.files: dict[str, dict[str, Any]] = {}
        self.content: dict[str, bytes] = {}
        self.user, self.scope = "user-1", gdrive.SCOPE
        self.revoked, self.incomplete, self.broken_page = False, False, False
        self.failures: list[int] = []  # status codes returned before the next Drive answers
        self.requests: list[tuple[str, str]] = []
        self.clock = 0
        self.transport = httpx.MockTransport(self.handle)
        self.add("docs", "Dokumente", mime=gdrive.FOLDER)
        self.add("note", "notiz.txt", b"hallo drive", parent="docs")
        self.add("doc", "Bericht", b"DOCX-EXPORT", mime=gdrive.NATIVE + "document")

    def add(self, file_id: str, name: str, data: bytes = b"", mime: str = "text/plain",
            parent: str = "root", **extra: Any) -> None:
        self.clock += 1
        stamp = f"2026-01-01T00:00:{self.clock:02d}Z"
        item = {"id": file_id, "name": name, "mimeType": mime, "parents": [parent], "version": "1",
                "createdTime": stamp, "modifiedTime": stamp, "ownedByMe": True, "trashed": False,
                "capabilities": {"canDownload": True}}
        if mime != gdrive.FOLDER and not mime.startswith(gdrive.NATIVE):
            item |= {"size": str(len(data)), "md5Checksum": hashlib.md5(data).hexdigest(),
                     "sha256Checksum": hashlib.sha256(data).hexdigest()}
        self.files[file_id] = item | extra
        self.content[file_id] = data

    def downloads(self) -> list[str]:
        return [url for method, url in self.requests if "alt=media" in url or "/export" in url]

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append((request.method, str(request.url)))
        if str(request.url) == gdrive.TOKEN_URL:
            form = {k: v[0] for k, v in parse_qs(request.content.decode()).items()}
            assert form["client_secret"] == CLIENT_SECRET
            if self.revoked:
                return httpx.Response(400, json={"error": "invalid_grant"})
            if form["grant_type"] == "authorization_code":
                assert form["code_verifier"] and form["redirect_uri"] == gdrive.REDIRECT_URI
                return httpx.Response(200, json={"access_token": ACCESS, "refresh_token": REFRESH,
                                                 "scope": self.scope})
            assert form["refresh_token"] == REFRESH
            return httpx.Response(200, json={"access_token": ACCESS})
        assert request.url.host == "www.googleapis.com" and request.headers["authorization"]
        if self.failures:
            return httpx.Response(self.failures.pop(0))
        path = request.url.path.removeprefix("/drive/v3")
        if path == "/about":
            return httpx.Response(200, json={"user": {"permissionId": self.user}})
        if path == "/files/root":
            return httpx.Response(200, json={"id": "root"})
        if path == "/files":
            items = list(self.files.values())
            second = request.url.params.get("pageToken") == "2"
            if second and self.broken_page:
                return httpx.Response(400)
            page: dict[str, Any] = {"files": items[2:] if second else items[:2],
                                    "incompleteSearch": self.incomplete}
            if not second:
                page["nextPageToken"] = "2"
            return httpx.Response(200, json=page)
        file_id = path.split("/")[2]
        if path.endswith("/export") and len(self.content[file_id]) > 1000:
            return httpx.Response(403, json={"error": {"errors": [{"reason": "exportSizeLimitExceeded"}]}})
        return httpx.Response(200, content=self.content[file_id])
