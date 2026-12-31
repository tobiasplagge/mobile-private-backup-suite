"""Build step: install `pyicloud_ipd` from the pinned icloudpd source (MIT, ADR-0007).

The published wheels contain a bundled program instead of the library, therefore the source
archive of one commit is downloaded and checked. Only the parts the adapter imports are kept.
"""
import hashlib
import io
import sys
import tarfile
import urllib.request
from pathlib import Path

COMMIT = "7c6eb78437be996e15adb8716e23d187387dc518"  # v1.36.2
SHA256 = "1ccd20454b7bb7f0c17d8be8eb8bf61c005926b2367b2182593f0b484e1f6dd6"
URL = f"https://github.com/icloud-photos-downloader/icloud_photos_downloader/archive/{COMMIT}.tar.gz"
KEEP = ("src/pyicloud_ipd/", "src/foundation/", "src/icloudpd/__init__.py", "src/icloudpd/paths.py")


def main(target: Path) -> None:
    with urllib.request.urlopen(URL, timeout=120) as response:  # noqa: S310 - fixed https URL
        data = response.read()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise SystemExit("icloudpd source does not match the pinned checksum")
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as archive:
        for member in archive.getmembers():
            name = member.name.partition("/")[2]
            if member.isfile() and (name.startswith(KEEP) or name == "LICENSE.md"):
                relative = "icloudpd-LICENSE.md" if name == "LICENSE.md" else name.removeprefix("src/")
                path = (target / relative).resolve()
                if not path.is_relative_to(target.resolve()):
                    raise SystemExit("unsafe path in archive")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(archive.extractfile(member).read())  # type: ignore[union-attr]


if __name__ == "__main__":
    main(Path(sys.argv[1]))
