import io
from datetime import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from ibs_core.service import create_app
from PIL import Image

PASSWORD = "correct horse battery"


def picture() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (640, 480), (200, 30, 30)).save(out, "PNG")
    return out.getvalue()


@pytest.fixture
def paths(tmp_path: Path) -> dict[str, Path]:
    result = {n: tmp_path / n for n in ("archive", "state", "secrets", "import")}
    source = result["import"] / "export"
    (source / "Fotos" / "leer").mkdir(parents=True)
    (source / "Fotos" / "bild.png").write_bytes(picture())
    (source / "Fotos" / "clip.mp4").write_bytes(bytes(range(256)) * 10_000)
    (source / "GEHEIM-Dateiname.txt").write_bytes(b"CANARY-CONTENT-4711\n" * 50)
    return result


class Api:
    def __init__(self, paths: dict[str, Path]):
        self.app = create_app(paths["archive"], paths["state"], paths["secrets"], paths["import"],
                              start_scheduler=False, backup_at=time(2, 0))
        self.client = TestClient(self.app, base_url="https://testserver")
        self.csrf = ""
        self.recovery = ""

    def post(self, url: str, body: object = None, csrf: bool = True):
        return self.client.post(url, json=body, headers={"x-csrf-token": self.csrf} if csrf else {})

    def setup(self, paths: dict[str, Path]) -> None:
        code = (paths["secrets"] / "setup-code.txt").read_text()
        done = self.post("/api/setup", {"code": code, "username": "admin", "password": PASSWORD}).json()
        self.csrf, self.recovery = done["csrf"], done["recovery_key"]
        assert self.post("/api/recovery/confirm", {"value": self.recovery[-9:]}).status_code == 200

    def account(self, name: str = "Test", source: str = "export") -> str:
        return self.post("/api/accounts", {"name": name, "source": source}).json()["id"]

    def run(self) -> None:
        scheduler = self.app.state.scheduler
        while not scheduler.jobs.empty():
            scheduler.run_job(*scheduler.jobs.get())


@pytest.fixture
def api(paths: dict[str, Path]) -> Api:
    result = Api(paths)
    result.setup(paths)
    return result
