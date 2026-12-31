"""Runs backups automatically: daily, after a restart and after missed slots."""
import logging
import queue
import threading
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from . import icloud
from .backup import resolve_source, run_backup
from .gdrive import Drive, ReauthRequired, run_drive_backup
from .store import Repository
from .vault import Vault

log = logging.getLogger("ibs.scheduler")
RETRY_AFTER = timedelta(hours=1)


def last_slot(now: datetime, at: time, zone: ZoneInfo) -> datetime:
    local = now.astimezone(zone)
    slot = datetime.combine(local.date(), at, zone)
    if slot > local:
        slot = datetime.combine(local.date() - timedelta(days=1), at, zone)
    return slot


def is_due(account: dict[str, Any], now: datetime, at: time, zone: ZoneInfo) -> bool:
    if account.get("auth") == "REAUTH_REQUIRED":  # no pointless hourly retries
        return False
    attempt = account["last_attempt"]  # last finished run, complete or partial
    if attempt and datetime.fromisoformat(attempt) >= last_slot(now, at, zone):
        return False
    run = account["last_run"]
    if run and run["result"] == "FAILED" and now - datetime.fromisoformat(run["finished"]) < RETRY_AFTER:
        return False
    return True


class Scheduler:
    def __init__(self, vault: Vault, import_root: Path, at: time = time(2, 0),
                 zone: str = "Europe/Berlin", drive_options: dict[str, Any] | None = None,
                 icloud_factory: icloud.Factory = icloud.Client):
        self.vault, self.import_root, self.at, self.zone = vault, import_root, at, ZoneInfo(zone)
        self.drive_options = drive_options or {}
        self.icloud_factory = icloud_factory
        self.jobs: queue.Queue[tuple[str, str]] = queue.Queue()
        self.pending: set[tuple[str, str]] = set()
        self._lock = threading.Lock()
        self._counts: dict[str, tuple[int, int]] = {}
        self._stop = threading.Event()
        self._threads: list[threading.Thread] = []
        with vault.update() as state:  # a restart interrupted these; they are still due
            for account in state["accounts"].values():
                account["running"] = None

    def _advance(self, account_id: str, size: int) -> None:
        with self._lock:
            files, total = self._counts.get(account_id, (0, 0))
            self._counts[account_id] = (files + 1, total + size)

    def activity(self, account_id: str) -> dict[str, Any]:
        with self._lock:
            files, total = self._counts.get(account_id, (0, 0))
            return {"queued": [kind for kind, key in self.pending if key == account_id],
                    "progress": {"files": files, "bytes": total}}

    def enqueue(self, kind: str, account_id: str) -> bool:
        with self._lock:
            if (kind, account_id) in self.pending:
                return False
            self.pending.add((kind, account_id))
        self.jobs.put((kind, account_id))
        return True

    def tick(self, now: datetime | None = None) -> None:
        state = self.vault.read()
        if not state["recovery_confirmed"]:
            return
        for account_id, account in state["accounts"].items():
            if is_due(account, now or datetime.now(timezone.utc), self.at, self.zone):
                self.enqueue("backup", account_id)

    def run_job(self, kind: str, account_id: str) -> None:
        try:
            self._run(kind, account_id)
        finally:  # even a failed state write must not block later runs
            with self._lock:
                self._counts.pop(account_id, None)
                self.pending.discard((kind, account_id))

    def _run(self, kind: str, account_id: str) -> None:
        with self.vault.update() as state:
            account = state["accounts"][account_id]
            account["running"] = kind
            name, source, source_type = account["name"], account["source"], account.get("type", "folder")
            credentials = state.get("credentials", {}).get(account_id)
        started = datetime.now(timezone.utc)
        outcome: dict[str, Any]
        try:
            repo = self.vault.repository(account_id)
            repo.progress = lambda size: self._advance(account_id, size)
            if kind == "backup":
                if source_type == "gdrive":
                    drive = Drive(dict(credentials), **self.drive_options)
                    try:
                        outcome = run_drive_backup(repo, drive, name)
                    finally:
                        drive.close()
                elif source_type == "icloud":
                    outcome = self._icloud(repo, account_id, dict(credentials), name)
                else:
                    outcome = run_backup(repo, resolve_source(self.import_root, source), name)
                result = outcome["status"]
            else:
                outcome = repo.verify()
                result = "FAILED" if outcome["errors"] else "COMPLETE"
        except ReauthRequired:
            outcome, result = {"error": "REAUTH_REQUIRED"}, "FAILED"
        except icloud.ApprovalRequired:
            outcome, result = {"error": "ADP_APPROVAL_REQUIRED"}, "FAILED"
        except Exception as exc:  # a failing job must never stop the scheduler
            log.error("%s job failed: %s", kind, type(exc).__name__)  # no file names in logs
            code = icloud.error_code(exc)
            outcome, result = {"error": type(exc).__name__ + (f" ({code})" if code else "")}, "FAILED"
        finished = datetime.now(timezone.utc).isoformat()
        with self.vault.update() as state:
            account = state["accounts"][account_id]
            account["running"] = None
            if kind == "backup":
                account["last_run"] = {"result": result, "finished": finished, **outcome}
                if outcome.get("error") == "REAUTH_REQUIRED":
                    account["auth"] = "REAUTH_REQUIRED"
                # an unanswered approval must not notify the Apple devices every hour
                if result != "FAILED" or outcome.get("error") == "ADP_APPROVAL_REQUIRED":
                    account["last_attempt"] = started.isoformat()
                if result == "COMPLETE":
                    account["last_success"] = started.isoformat()
            else:
                account["last_verify"] = {"result": result, "finished": finished, **outcome}

    def _icloud(self, repo: Repository, account_id: str, credentials: dict[str, Any],
                name: str) -> dict[str, Any]:
        before = credentials.get("session")
        try:
            with icloud.connected(self.icloud_factory, credentials) as client:
                return icloud.run_icloud_backup(repo, client.library(), name)
        finally:  # keep refreshed cookies, unless the user signed in again meanwhile
            with self.vault.update() as state:
                stored = state["credentials"][account_id]
                if stored.get("session") == before:
                    stored["session"] = credentials.get("session")

    def _work(self) -> None:
        while not self._stop.is_set():
            try:
                job = self.jobs.get(timeout=1)
            except queue.Empty:
                continue
            try:
                self.run_job(*job)
            except Exception as exc:
                log.error("job bookkeeping failed: %s", type(exc).__name__)

    def _plan(self) -> None:
        while not self._stop.is_set():
            try:
                self.tick()
            except Exception as exc:
                log.error("planning failed: %s", type(exc).__name__)
            self._stop.wait(30)

    def start(self) -> None:
        self._threads = [threading.Thread(target=self._work, daemon=True),
                         threading.Thread(target=self._plan, daemon=True)]
        for thread in self._threads:
            thread.start()

    def stop(self) -> None:
        self._stop.set()
        for thread in self._threads:
            thread.join(timeout=5)
