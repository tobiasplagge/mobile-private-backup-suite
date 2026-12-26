"""Immutable, encrypted, account-scoped repository."""
import hashlib
import json
import os
import uuid
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, BinaryIO, cast

from . import crypto, fsutil

Entry = dict[str, Any]
Manifest = dict[str, Any]


class _ChunkReader:
    """File-like view of a download stream, so that it can be encrypted on the fly."""

    def __init__(self, chunks: Iterable[bytes]):
        self.chunks, self.buffer = iter(chunks), bytearray()

    def read(self, size: int) -> bytes:
        while len(self.buffer) < size:
            chunk = next(self.chunks, None)
            if chunk is None:
                break
            self.buffer += chunk
        result = bytes(self.buffer[:size])
        del self.buffer[:size]
        return result


class Repository:
    def __init__(self, archive: Path, account_id: str, key: bytes):
        self.account_id = str(uuid.UUID(account_id))
        self.key = key
        self.progress: Callable[[int], None] = lambda size: None
        self.root = archive / "accounts" / self.account_id

    # --- blobs ---
    def blob_path(self, name: str) -> Path:
        if len(name) != 64 or set(name) - set("0123456789abcdef"):
            raise ValueError("invalid blob name")
        return self.root / "blobs" / "hmac" / name[:2] / name

    def add(self, source: BinaryIO, known: dict[str, Entry]) -> Entry:
        """Encrypt `source` into the store. Plaintext never touches the archive disk."""
        digest, length = hashlib.sha256(), 0
        while part := source.read(crypto.CHUNK):
            digest.update(part)
            length += len(part)
        sha256 = digest.hexdigest()
        name = crypto.name_for(self.key, sha256)
        if self.blob_path(name).exists():  # unchanged content: verify, do not rewrite
            return self._reuse(name, sha256, length, known)
        source.seek(0)
        return self._ingest(source, known)

    def add_stream(self, chunks: Iterable[bytes], known: dict[str, Entry]) -> Entry:
        """Like `add` for data that can only be read once."""
        return self._ingest(cast(BinaryIO, _ChunkReader(chunks)), known)

    def reference(self, sha256: str, size: int, known: dict[str, Entry]) -> Entry | None:
        """Entry for already stored content (verified), or None."""
        name = crypto.name_for(self.key, sha256)
        return self._reuse(name, sha256, size, known) if self.blob_path(name).exists() else None

    def _ingest(self, source: BinaryIO, known: dict[str, Entry]) -> Entry:
        staging = self.root / "staging"
        staging.mkdir(parents=True, exist_ok=True)
        temp = staging / f"{uuid.uuid4().hex}.part"
        try:
            with open(temp, "xb") as target:
                result = crypto.encrypt_stream(self.key, self.account_id, source, target)
                target.flush()
                os.fsync(target.fileno())
            name = crypto.name_for(self.key, result.sha256)
            entry = {"blob": name, "salt": result.salt, "sha256": result.sha256,
                     "cipher_sha256": result.cipher_sha256, "size": result.size}
            if fsutil.commit_new(temp, self.blob_path(name)):
                known[result.sha256] = entry
                return dict(entry)
            return self._reuse(name, result.sha256, result.size, known)
        finally:
            temp.unlink(missing_ok=True)

    def _reuse(self, name: str, sha256: str, size: int, known: dict[str, Entry]) -> Entry:
        """Reference an existing blob only after verifying it."""
        old = known.get(sha256) or self._describe(name, sha256, size)
        self.check(old)
        known[sha256] = old
        return {k: old[k] for k in ("blob", "salt", "sha256", "cipher_sha256", "size")}

    def _describe(self, name: str, sha256: str, size: int) -> Entry:
        """Entry for an orphaned blob (crash before the manifest was committed)."""
        path = self.blob_path(name)
        with open(path, "rb") as handle:
            salt = handle.read(crypto.HEADER)[len(crypto.MAGIC):].hex()
            handle.seek(0)
            cipher = hashlib.file_digest(handle, "sha256").hexdigest()
        return {"blob": name, "salt": salt, "sha256": sha256, "cipher_sha256": cipher, "size": size}

    def read(self, entry: Entry, start: int = 0, end: int | None = None) -> Iterator[bytes]:
        with open(self.blob_path(entry["blob"]), "rb") as handle:
            yield from crypto.decrypt_range(self.key, self.account_id, handle, entry["salt"], start, end)

    def check(self, entry: Entry) -> None:
        """Full verification of one referenced blob. Raises on any mismatch."""
        with open(self.blob_path(entry["blob"]), "rb") as handle:
            if hashlib.file_digest(handle, "sha256").hexdigest() != entry["cipher_sha256"]:
                raise crypto.CryptoError("ciphertext hash mismatch")
        plain, size = hashlib.sha256(), 0
        for part in self.read(entry):
            plain.update(part)
            size += len(part)
        if (plain.hexdigest() != entry["sha256"] or size != entry["size"]
                or crypto.name_for(self.key, plain.hexdigest()) != entry["blob"]):
            raise crypto.CryptoError("content mismatch")

    # --- manifests (the durable commit marker) ---
    def commit_manifest(self, manifest: Manifest) -> str:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        snapshot_id = f"{stamp}-{uuid.uuid4().hex[:8]}"
        manifest = manifest | {"schema_version": 1, "account_id": self.account_id, "id": snapshot_id}
        data = crypto.seal(crypto.derive(self.key, "manifest"), json.dumps(manifest).encode(),
                           f"{self.account_id}/{snapshot_id}")
        fsutil.write_new(self.root / "manifests" / snapshot_id / "manifest.enc", data)
        return snapshot_id

    def snapshot_ids(self) -> list[str]:
        return sorted(p.parent.name for p in (self.root / "manifests").glob("*/manifest.enc"))

    def manifest(self, snapshot_id: str) -> Manifest:
        if snapshot_id not in self.snapshot_ids():
            raise KeyError(snapshot_id)
        data = (self.root / "manifests" / snapshot_id / "manifest.enc").read_bytes()
        plain = crypto.unseal(crypto.derive(self.key, "manifest"), data, f"{self.account_id}/{snapshot_id}")
        result: Manifest = json.loads(plain)
        return result

    def verify(self) -> dict[str, Any]:
        seen: set[tuple[str, str]] = set()
        errors: list[dict[str, str]] = []
        for snapshot_id in self.snapshot_ids():
            try:
                entries = self.manifest(snapshot_id)["entries"]
            except (crypto.CryptoError, OSError, ValueError) as exc:
                errors.append({"snapshot": snapshot_id, "path": "", "error": type(exc).__name__})
                continue
            for entry in entries:
                key = (entry["blob"], entry["salt"])
                if key in seen:
                    continue
                seen.add(key)
                try:
                    self.check(entry)
                    self.progress(entry["size"])
                except (crypto.CryptoError, OSError) as exc:
                    errors.append({"snapshot": snapshot_id, "path": entry["path"],
                                   "error": type(exc).__name__})
        return {"checked": len(seen), "errors": errors}

    # --- encrypted previews (derived, rebuildable) ---
    def preview_path(self, entry: Entry, kind: str) -> Path:
        return self.root / "previews" / f"{self.blob_path(entry['blob']).name}.{kind}"

    def load_preview(self, entry: Entry, kind: str) -> bytes | None:
        path = self.preview_path(entry, kind)
        if not path.exists():
            return None
        return crypto.unseal(crypto.derive(self.key, "preview"), path.read_bytes(), path.name)

    def save_preview(self, entry: Entry, kind: str, data: bytes) -> None:
        path = self.preview_path(entry, kind)
        fsutil.replace(path, crypto.seal(crypto.derive(self.key, "preview"), data, path.name))
