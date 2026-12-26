"""First data source: a read-only import folder (e.g. an unpacked Apple data export)."""
import os
import stat
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .crypto import CryptoError
from .store import Repository


class SourceUnavailable(Exception):
    pass


def resolve_source(import_root: Path, relative: str) -> Path:
    root = import_root.resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or not path.is_dir():
        raise SourceUnavailable("source folder is not available")
    return path


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def run_backup(repo: Repository, source: Path, account_name: str) -> dict[str, Any]:
    started = _now()
    known: dict[str, Any] = {}
    ids = repo.snapshot_ids()
    entries: list[dict[str, Any]] = []
    dirs: list[str] = []
    errors: list[dict[str, str]] = []
    if ids:
        try:
            known = {e["sha256"]: e for e in repo.manifest(ids[-1])["entries"]}
        except CryptoError:  # keep backing up, but never report this run as complete
            errors.append({"path": "", "error": "previous manifest is damaged"})

    def failed(path: Path, reason: str) -> None:
        errors.append({"path": path.relative_to(source).as_posix(), "error": reason})

    def walk_error(exc: OSError) -> None:
        failed(Path(exc.filename), "unreadable directory")

    if not source.is_dir():
        raise SourceUnavailable("source folder is not available")
    for folder, subdirs, files in os.walk(source, onerror=walk_error, followlinks=False):
        for name in sorted(subdirs):
            path = Path(folder, name)
            if path.is_symlink() or path.is_junction():
                subdirs.remove(name)
                failed(path, "link skipped")
            else:
                dirs.append(path.relative_to(source).as_posix())
        for name in sorted(files):
            path = Path(folder, name)
            try:
                before = path.lstat()
                if not stat.S_ISREG(before.st_mode):
                    failed(path, "not a regular file")
                    continue
                flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
                with open(os.open(path, flags), "rb") as handle:
                    entry = repo.add(handle, known)
                after = path.lstat()
                if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns) \
                        or entry["size"] != after.st_size:
                    failed(path, "changed while reading")
                    continue
                entries.append(entry | {"path": path.relative_to(source).as_posix(),
                                        "mtime_ns": before.st_mtime_ns})
                repo.progress(entry["size"])
            except CryptoError:  # the other files must still be saved
                failed(path, "stored copy is damaged")
            except OSError as exc:
                if exc.errno == 28:  # disk full: abort, never report success
                    raise
                failed(path, type(exc).__name__)
    manifest = {"account_name": account_name, "source": "import-folder", "started": started,
                "finished": _now(), "status": "PARTIAL" if errors else "COMPLETE",
                "entries": entries, "dirs": dirs, "errors": errors}
    snapshot_id = repo.commit_manifest(manifest)
    return {"snapshot": snapshot_id, "status": manifest["status"], "files": len(entries),
            "errors": len(errors)}
