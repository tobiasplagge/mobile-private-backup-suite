"""Safe export names, offline recovery and streaming ZIP downloads."""
import argparse
import base64
import getpass
import io
import json
import os
import re
import unicodedata
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from . import crypto
from .store import Repository

RESERVED = re.compile(r"^(con|prn|aux|nul|com\d|lpt\d)(\..*)?$", re.IGNORECASE)


def safe_parts(path: str) -> list[str]:
    parts = []
    for part in path.split("/"):
        part = unicodedata.normalize("NFC", part)
        part = re.sub(r'[\x00-\x1f<>:"\\|?*]', "_", part).rstrip(" .")
        if not part:
            part = "_"
        if RESERVED.match(part):
            part = "_" + part
        parts.append(part[:200])
    return parts


def mapping(paths: list[str]) -> dict[str, str]:
    """Original path -> unique, traversal-free export path."""
    used: set[str] = set()
    result = {}
    for path in sorted(paths):
        candidate = "/".join(safe_parts(path))
        stem, suffix = os.path.splitext(candidate)
        number = 1
        while candidate.casefold() in used:
            number += 1
            candidate = f"{stem} ({number}){suffix}"
        used.add(candidate.casefold())
        result[path] = candidate
    return result


class _Buffer(io.RawIOBase):
    def __init__(self) -> None:
        self.data = bytearray()

    def writable(self) -> bool:
        return True

    def write(self, chunk: Any) -> int:
        self.data += chunk
        return len(chunk)

    def take(self) -> bytes:
        data, self.data = bytes(self.data), bytearray()
        return data


def zip_stream(repo: Repository, entries: list[dict[str, Any]]) -> Iterator[bytes]:
    buffer = _Buffer()
    names = mapping([e["path"] for e in entries])
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        for entry in entries:
            with archive.open(names[entry["path"]], "w", force_zip64=True) as target:
                for part in repo.read(entry):
                    target.write(part)
                    yield buffer.take()
    yield buffer.take()


def recover(archive: Path, recovery_key: str, target: Path,
            snapshot: str | None = None) -> tuple[int, list[str]]:
    """Restore the newest (or a given) snapshot of every account without NAS secrets.

    Damaged parts are skipped and reported; partial output files are removed.
    """
    if target.exists() and any(target.iterdir()):
        raise FileExistsError("target directory must be empty")
    count = 0
    failures: list[str] = []
    for key_file in sorted((archive / "accounts").glob("*/key.json")):
        account_id = key_file.parent.name
        try:
            wrapped = base64.b64decode(json.loads(key_file.read_bytes())["recovery"])
            key = crypto.unwrap_with_recovery(recovery_key, wrapped, account_id)
            repo = Repository(archive, account_id, key)
            ids = repo.snapshot_ids()
            if not ids or (snapshot and snapshot not in ids):
                continue
            manifest = repo.manifest(snapshot or ids[-1])
        except (crypto.CryptoError, OSError, ValueError, KeyError) as exc:
            failures.append(f"Konto {account_id}: {type(exc).__name__}")
            continue
        base = target / account_id
        names = mapping([e["path"] for e in manifest["entries"]])
        for folder in manifest["dirs"]:
            (base / "files" / Path(*safe_parts(folder))).mkdir(parents=True, exist_ok=True)
        for entry in manifest["entries"]:
            out = base / "files" / names[entry["path"]]
            created = False
            try:
                out.parent.mkdir(parents=True, exist_ok=True)
                with open(out, "xb") as handle:
                    created = True
                    for part in repo.read(entry):
                        handle.write(part)
                os.utime(out, ns=(entry["mtime_ns"], entry["mtime_ns"]))
                count += 1
            except (crypto.CryptoError, OSError) as exc:
                if created:  # never remove a file another entry restored
                    out.unlink()
                failures.append(f"{entry['path']}: {type(exc).__name__}")
        base.mkdir(parents=True, exist_ok=True)
        (base / "manifest.json").write_text(json.dumps(manifest | {"export_names": names}), "utf-8")
    return count, failures


def main() -> None:
    parser = argparse.ArgumentParser(description="Restore an archive with the recovery key.")
    parser.add_argument("archive", type=Path)
    parser.add_argument("target", type=Path)
    parser.add_argument("--snapshot")
    args = parser.parse_args()
    key = getpass.getpass("Recovery-Key: ")  # never as argument or environment variable
    count, failures = recover(args.archive, key, args.target, args.snapshot)
    print(f"{count} Dateien wiederhergestellt, {len(failures)} Fehler")
    for failure in failures:
        print("FEHLER", failure)
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
