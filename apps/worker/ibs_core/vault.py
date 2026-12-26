"""Master key, account keys and the encrypted state file."""
import base64
import json
import os
import secrets
import threading
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from . import crypto, fsutil
from .store import Repository


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


class Vault:
    def __init__(self, archive: Path, state_dir: Path, secrets_dir: Path):
        self.archive = archive
        self.state_file = state_dir / "state.enc"
        self.master_file = secrets_dir / "master.key"
        self.setup_code_file = secrets_dir / "setup-code.txt"
        self._lock = threading.RLock()
        if self.state_file.exists() and not self.master_file.exists():
            # Never silently create a new key next to existing data.
            raise RuntimeError("state exists but the master key is missing")
        if not self.master_file.exists():
            fsutil.write_new(self.master_file, os.urandom(32))
        self.master = self.master_file.read_bytes()
        if len(self.master) != 32:
            raise RuntimeError("invalid master key")
        if not self.state_file.exists():
            self._save({"users": {}, "accounts": {}, "recovery_public": "",
                        "recovery_check": "", "recovery_confirmed": False})
            fsutil.replace(self.setup_code_file, secrets.token_urlsafe(12).encode())

    def _save(self, state: dict[str, Any]) -> None:
        data = crypto.seal(crypto.derive(self.master, "state"), json.dumps(state).encode(), "state")
        fsutil.replace(self.state_file, data)

    def read(self) -> dict[str, Any]:
        with self._lock:
            key = crypto.derive(self.master, "state")
            result: dict[str, Any] = json.loads(crypto.unseal(key, self.state_file.read_bytes(), "state"))
            return result

    @contextmanager
    def update(self) -> Iterator[dict[str, Any]]:
        with self._lock:
            state = self.read()
            yield state
            self._save(state)

    # --- recovery key and account keys ---
    def _write_key_file(self, account_id: str, key: bytes, public: bytes) -> None:
        document = {
            "master": b64(crypto.seal(crypto.derive(self.master, "wrap"), key, account_id)),
            "recovery": b64(crypto.wrap_for_recovery(public, key, account_id)),
        }
        fsutil.replace(self.archive / "accounts" / account_id / "key.json", json.dumps(document).encode())

    def account_key(self, account_id: str) -> bytes:
        path = self.archive / "accounts" / str(uuid.UUID(account_id)) / "key.json"
        wrapped = base64.b64decode(json.loads(path.read_bytes())["master"])
        return crypto.unseal(crypto.derive(self.master, "wrap"), wrapped, account_id)

    def new_recovery_key(self) -> str:
        """Only possible until the user confirmed the key."""
        with self.update() as state:
            if state["recovery_confirmed"]:
                raise PermissionError("recovery key already confirmed")
            text, public = crypto.new_recovery_pair()
            state["recovery_public"] = b64(public)
            state["recovery_check"] = text.replace("-", "")[-8:]
            for account_id in state["accounts"]:
                self._write_key_file(account_id, self.account_key(account_id), public)
            return text

    def confirm_recovery(self, last_characters: str) -> bool:
        with self.update() as state:
            given = last_characters.replace("-", "").replace(" ", "").upper()
            expected = state["recovery_check"].encode()
            if expected and secrets.compare_digest(given.encode(), expected):
                state["recovery_confirmed"] = True
            return bool(state["recovery_confirmed"])

    def create_account(self, name: str, source: str, kind: str = "folder",
                       credentials: dict[str, str] | None = None) -> str:
        with self.update() as state:
            if not state["recovery_public"]:
                raise PermissionError("no recovery key yet")
            account_id = str(uuid.uuid4())
            self._write_key_file(account_id, crypto.new_key(), base64.b64decode(state["recovery_public"]))
            if credentials:  # kept apart from the account so it is never serialised to the API
                state.setdefault("credentials", {})[account_id] = credentials
            state["accounts"][account_id] = {"name": name, "type": kind, "source": source,
                                             "auth": "READY", "last_run": None,
                                             "last_success": None,
                                             "last_attempt": None, "last_verify": None, "running": None}
            return account_id

    def repository(self, account_id: str) -> Repository:
        return Repository(self.archive, account_id, self.account_key(account_id))
