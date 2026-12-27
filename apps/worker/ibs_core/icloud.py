"""Read-only iCloud Photos source on top of icloudpd's `pyicloud_ipd` (ADR-0007).

Every request the library makes passes `permitted()`: sign-in, a few read queries and downloads.
Session files exist only in a temporary folder (tmpfs in the container) while the library runs;
between runs they are part of the encrypted state file. The library is imported lazily, so the
rest of the suite works without it.
"""
import base64
import hashlib
import json
import logging
import re
import tempfile
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from .crypto import CryptoError
from .gdrive import ReauthRequired
from .store import Entry, Repository

PHOTOS = r"/database/1/com\.apple\.photos\.cloud/production/(private|shared)"
ALLOWED = (  # (methods, host, path); nothing that writes photos is listed
    ("GET", r"idmsa\.apple\.com", r"/appleauth/auth(/2sv/trust|/verify/trusteddevice)?"),
    ("POST", r"idmsa\.apple\.com",
     r"/appleauth/auth/(signin/(init|complete)|repair/complete|verify/(trusteddevice|phone)/securitycode)"),
    ("PUT", r"idmsa\.apple\.com", r"/appleauth/auth/verify/(phone|trusteddevice/securitycode)"),
    ("POST", r"setup\.icloud\.com",
     r"/setup/ws/1/(accountLogin|validate|requestWebAccessState|enableDeviceConsentForPCS|requestPCS)"),
    ("GET", r"setup\.icloud\.com", r"/setup/ws/1/generateSessionIdToken"),
    ("POST", r"p\d+-ckdatabasews\.icloud\.com",
     PHOTOS + r"/(records/query|internal/records/query/batch|zones/list)"),
    ("GET", r"([a-z0-9-]+\.)+icloud-content\.com", r"/.*"),
)
SKIPPED_KEYS = {"downloadURL", "wrappingKey"}  # short-lived links and key material
SMALL = ("medium", "thumb", "small")  # previews Apple derives from the files we keep
ATTEMPTS = 3
MAX_SESSION_FILE = 512 * 1024


class ICloudError(Exception):
    """A failure with a message that is safe to show."""


class ApprovalRequired(Exception):
    """Advanced Data Protection: the access has to be confirmed on an Apple device."""


class CodeRejected(Exception):
    pass


class NetworkDown(Exception):
    """Apple cannot be reached: fail the run instead of committing a hollow snapshot."""


UNREACHABLE = {"PyiCloudConnectionErrorException", "PyiCloudServiceUnavailableException",
               "ConnectionError", "ConnectTimeout", "ReadTimeout"}


def from_library(exc: BaseException) -> bool:
    return type(exc).__module__.startswith("pyicloud_ipd")


def error_code(exc: BaseException | None) -> str:
    """Apple's numeric or symbolic error code; never the message, it can contain account data."""
    pending: list[Any] = [exc]
    for _ in range(8):
        if not pending:
            break
        item = pending.pop(0)
        code = str(getattr(item, "code", "") or "")
        if re.fullmatch(r"-?\d{1,6}|[A-Z][A-Z_]{2,39}", code):
            return code
        if isinstance(item, BaseException):
            pending += [item.__cause__, *item.args]
    return ""


def permitted(method: str, url: str) -> bool:
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.port not in (None, 443) or parts.username:
        return False
    host, path = parts.hostname or "", parts.path
    if "/../" in path or "%" in path and "icloud-content" not in host:
        return False
    return any(method.upper() == m and re.fullmatch(h, host) and re.fullmatch(p, path)
               for m, h, p in ALLOWED)


def load_library(proxy: str | None) -> Any:
    """Import pyicloud_ipd and force all of its requests through the allowlist and the proxy."""
    from pyicloud_ipd import base, session

    # Library messages can quote Apple's responses, which contain account data.
    for name in ("pyicloud_ipd", "foundation"):
        logging.getLogger(name).setLevel(logging.CRITICAL + 1)

    class GuardedSession(session.PyiCloudSession):  # type: ignore[misc]
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, **kwargs)
            self.trust_env = False
            if proxy:
                self.proxies = {"https": proxy}

        def send(self, request: Any, **kwargs: Any) -> Any:
            # every request passes here, also redirects and the library's prepared requests
            if not permitted(request.method, request.url):
                raise ICloudError("request is not on the read-only allowlist")
            kwargs["timeout"] = kwargs.get("timeout") or 60
            return super().send(request, **kwargs)

    def refuse(*_: object, **__: object) -> None:
        raise ICloudError("the password would have been sent without SRP")

    base.PyiCloudSession = GuardedSession
    base.PyiCloudService._authenticate_raw_password = refuse
    return base.PyiCloudService


class Client:
    """One signed-in library instance together with its temporary session folder."""

    def __init__(self, apple_id: str, password: str | None, session: dict[str, str] | None,
                 proxy: str | None = None):
        service_class = load_library(proxy)
        from pyicloud_ipd import exceptions

        self._folder = tempfile.TemporaryDirectory(prefix="ibs-icloud-")
        self.folder = Path(self._folder.name)
        self.password = password
        for name, content in (session or {}).items():
            (self.folder / Path(name).name).write_bytes(base64.b64decode(content))
        try:
            self.service = service_class("com", apple_id, lambda: self.password,
                                         cookie_directory=str(self.folder))
        except exceptions.PyiCloudFailedLoginException as exc:
            self.close()
            raise ReauthRequired from exc  # never retry a refused login: Apple locks accounts
        except BaseException:
            self.close()
            raise

    def session_files(self) -> dict[str, str]:
        return {p.name: base64.b64encode(p.read_bytes()).decode() for p in self.folder.iterdir()
                if p.is_file() and p.stat().st_size <= MAX_SESSION_FILE}

    def needs_code(self) -> bool:
        return bool(self.service.requires_2fa or self.service.requires_2sa)

    def phones(self) -> list[dict[str, Any]]:
        phones = self.service.get_trusted_phone_numbers()
        if not phones and self.service.get_security_key_challenge():
            raise ICloudError("Anmeldung mit Sicherheitsschlüssel wird noch nicht unterstützt")
        return [{"id": p.id, "number": p.obfuscated_number} for p in phones]

    def push_code(self) -> None:
        self.service.trigger_push_notification()

    def send_sms(self, phone_id: int) -> None:
        if not self.service.send_2fa_code_sms(phone_id):
            raise ICloudError("SMS konnte nicht angefordert werden")

    def verify_code(self, code: str, phone_id: int | None) -> None:
        ok = (self.service.validate_2fa_code(code) if phone_id is None
              else self.service.validate_2fa_code_sms(phone_id, code))
        if not ok:
            raise CodeRejected
        self.service.authenticate()

    def approve_protected_data(self) -> None:
        """Advanced Data Protection: asks the Apple devices and waits up to two minutes."""
        from pyicloud_ipd import exceptions

        try:
            self.service.request_pcs_consent("photos")
        except exceptions.PyiCloudFailedLoginException as exc:
            raise ApprovalRequired from exc

    def library(self) -> Any:
        photos = self.service.photos
        photos.ensure_indexing_checked()
        return photos

    def close(self) -> None:
        self._folder.cleanup()


Factory = Callable[[str, str | None, dict[str, str] | None], Any]


@contextmanager
def connected(factory: Factory, credentials: dict[str, Any]) -> Iterator[Any]:
    """Signed-in client for one job. Changed cookies and tokens are written back into `credentials`."""
    client = factory(credentials["apple_id"], credentials.get("password"), credentials.get("session"))
    try:
        if client.needs_code():
            raise ReauthRequired
        if credentials.get("adp"):
            client.approve_protected_data()
        yield client
    finally:
        credentials["session"] = client.session_files()
        client.close()


def _clean(name: str) -> str:
    name = re.sub(r"[\x00-\x1f/\\]", "_", name).strip()
    return "_" if name in ("", ".", "..") else name[-180:]


def redact(value: Any) -> Any:
    """The record with every field Apple returned for the query, minus links and key material."""
    if isinstance(value, dict):
        return {k: redact(v) for k, v in value.items() if k not in SKIPPED_KEYS}
    if isinstance(value, list):
        return [redact(v) for v in value]
    return value


def files_of(asset: Any) -> list[tuple[str, str, int, str, str]]:
    """(kind, type, size, url, checksum) of every distinct full-quality file of one asset."""
    found = [(f"{'live-' if 'Live' in type(key).__name__ else ''}{key.value}", v.type, v.size, v.url,
              v.checksum)
             for key, v in asset.versions.items() if key.value not in SMALL]
    # The library has no edited version for videos; take it from the raw record.
    edited = asset._asset_record["fields"].get("resVidFullRes")
    if edited and not any(kind == "adjusted" for kind, *_ in found):
        value = edited["value"]
        found.append(("adjusted", "com.apple.quicktime-movie", value["size"], value["downloadURL"],
                      value["fileChecksum"]))
    order = {"original": 0, "live-original": 1, "alternative": 2, "adjusted": 3, "live-adjusted": 4}
    result, seen = [], set()
    for item in sorted(found, key=lambda f: order.get(f[0], 9)):
        if item[4] not in seen:
            seen.add(item[4])
            result.append(item)
    return result


def file_name(original: str, kind: str, file_type: str) -> str:
    stem, dot, suffix = original.rpartition(".")
    if not stem:
        stem, suffix = original, ""
    extensions = {"public.heic": "HEIC", "public.heif": "HEIF", "public.jpeg": "JPG", "public.png": "PNG",
                  "com.apple.quicktime-movie": "MOV", "com.adobe.raw-image": "DNG",
                  "public.mpeg-4": "MP4"}
    if kind != "original" or not suffix:
        suffix = extensions.get(file_type, suffix or file_type.rsplit(".", 1)[-1])
    label = {"alternative": "_alternativ", "adjusted": "_bearbeitet", "live-adjusted": "_bearbeitet"}
    return _clean(f"{stem}{label.get(kind, '')}.{suffix}")


def _download(library: Any, repo: Repository, asset: Any, url: str, size: int,
              known: dict[str, Entry]) -> Entry:
    for attempt in range(ATTEMPTS):
        try:
            response = asset.download(library.session, url)
            with response:
                if response.status_code not in (200, 206):
                    raise ICloudError(f"download returned {response.status_code}")
                entry = repo.add_stream(response.iter_content(1 << 20), known)
            if entry["size"] != size:
                raise ICloudError("size differs from the size Apple reported")
            return entry
        except CryptoError:
            raise
        except Exception as exc:
            # requests' errors are OSErrors, the library's are not
            unreachable = type(exc).__name__ in UNREACHABLE
            if isinstance(exc, OSError) and exc.errno == 28:  # disk full
                raise
            if not (unreachable or isinstance(exc, OSError)):
                if from_library(exc):
                    raise ICloudError(f"download failed ({error_code(exc) or type(exc).__name__})") from exc
                raise
            if attempt == ATTEMPTS - 1:
                if unreachable:
                    raise NetworkDown from exc
                raise ICloudError(f"download failed ({type(exc).__name__})") from exc
            time.sleep(2.0**attempt)
    raise AssertionError("unreachable")


def run_icloud_backup(repo: Repository, library: Any, account_name: str) -> dict[str, Any]:
    started = datetime.now(timezone.utc).isoformat()
    errors: list[dict[str, str]] = []
    previous: dict[tuple[str, str], Entry] = {}
    known: dict[str, Entry] = {}
    ids = repo.snapshot_ids()
    if ids:
        try:
            for old in repo.manifest(ids[-1])["entries"]:
                known[old["sha256"]] = old
                if "kind" in old.get("remote", {}):
                    previous[old["remote"]["id"], old["remote"]["kind"]] = old
        except CryptoError:
            errors.append({"path": "", "error": "previous manifest is damaged"})
    used = {e["path"] for e in previous.values()}
    entries: list[Entry] = []
    seen: set[str] = set()

    def place(key: tuple[str, str], folder: str, name: str) -> str:
        if key in previous:  # keep the path of an already saved file
            return str(previous[key]["path"])
        path = f"{folder}/{name}"
        if path in used:
            stem, dot, suffix = name.rpartition(".")
            tag = hashlib.sha256(key[0].encode()).hexdigest()[:8]
            path = f"{folder}/{stem} ({tag}){dot}{suffix}"
        used.add(path)
        return path

    for album, prefix in ((library.all, ""), (library.hidden, "_Ausgeblendet/")):
        expected, listed = len(album), 0
        for asset in album:
            asset_id = str(asset._asset_record["recordName"])
            if asset_id in seen:
                continue
            seen.add(asset_id)
            listed += 1
            original = hashlib.sha256(asset_id.encode()).hexdigest()[:16]  # until the name is read

            def record(kind: str, folder: str, name: str, content: Entry, remote: dict[str, Any],
                       stamp: int, asset_id: str = asset_id) -> None:
                entries.append(content | {"path": place((asset_id, kind), folder, name), "mtime_ns": stamp,
                                          "remote": remote | {"id": asset_id, "kind": kind}})

            try:
                original = _clean(asset.calculate_filename() or original)
                taken = asset.asset_date
                month = f"{taken.year:04d}/{taken.month:02d}"
                stamp = int(taken.timestamp() * 10**9) if taken.year >= 1970 else 0
                for kind, file_type, size, url, checksum in files_of(asset):
                    old = previous.get((asset_id, kind))
                    name = file_name(original, kind, file_type)
                    content = None
                    if old and old["remote"]["checksum"] == checksum and old["size"] == size:
                        content = repo.reference(old["sha256"], size, known)
                    if content is None:
                        content = _download(library, repo, asset, url, size, known)
                    record(kind, f"{prefix}Fotos/{month}", name, content, {"checksum": checksum}, stamp)
                    repo.progress(content["size"])
                raw = {"asset": redact(asset._asset_record), "master": redact(asset._master_record),
                       "removed": sorted(SKIPPED_KEYS)}
                data = json.dumps(raw, sort_keys=True, ensure_ascii=False).encode()
                record("metadata", f"{prefix}Metadaten/{month}", original + ".json",
                       repo.add_stream([data], known), {}, stamp)
            except CryptoError:
                errors.append({"path": original, "error": "stored copy is damaged"})
            except ICloudError as exc:
                errors.append({"path": original, "error": str(exc)})
            except OSError as exc:
                if exc.errno == 28:  # disk full: abort, never report success
                    raise
                errors.append({"path": original, "error": type(exc).__name__})
            except (KeyError, ValueError, TypeError, OverflowError) as exc:  # unexpected record from Apple
                errors.append({"path": original, "error": type(exc).__name__})
        if listed < expected:
            errors.append({"path": prefix, "error": f"incomplete listing: {listed} of {expected}"})

    manifest = {"account_name": account_name, "source": "icloud-photos", "started": started,
                "finished": datetime.now(timezone.utc).isoformat(),
                "status": "PARTIAL" if errors else "COMPLETE", "entries": entries,
                "dirs": _folders(e["path"] for e in entries), "errors": errors,
                "skipped": ["Alben-Zuordnung, geteilte Mediathek und „Zuletzt gelöscht“ "
                            "werden noch nicht gesichert"]}
    snapshot_id = repo.commit_manifest(manifest)
    return {"snapshot": snapshot_id, "status": manifest["status"], "files": len(entries),
            "errors": len(errors)}


def _folders(paths: Any) -> list[str]:
    result: set[str] = set()
    for path in paths:
        parts = path.split("/")[:-1]
        result.update("/".join(parts[: i + 1]) for i in range(len(parts)))
    return sorted(result)
