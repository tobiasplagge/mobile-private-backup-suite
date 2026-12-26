import os
import uuid
from pathlib import Path


def fsync_dir(path: Path) -> None:
    if os.name == "nt":  # directories cannot be opened for fsync on Windows
        return
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write_temp(path: Path, data: bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    with open(os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    return temp


def commit_new(temp: Path, final: Path) -> bool:
    """Atomically publish `temp` as `final` without ever overwriting. False if it exists."""
    final.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(temp, final)
        created = True
    except FileExistsError:
        created = False
    temp.unlink()
    fsync_dir(final.parent)
    return created


def write_new(path: Path, data: bytes) -> None:
    if not commit_new(_write_temp(path, data), path):
        raise FileExistsError(path)


def replace(path: Path, data: bytes) -> None:
    os.replace(_write_temp(path, data), path)
    fsync_dir(path.parent)
