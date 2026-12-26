"""Core service with a simulated Google, for tests/e2e_ui.py only.

Usage: python tests/e2e_core_fake.py <data-dir>
"""
import sys
from pathlib import Path

import uvicorn

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).parents[1] / "apps" / "worker")]

from fake_google import FakeGoogle  # noqa: E402
from ibs_core.service import create_app  # noqa: E402

data = Path(sys.argv[1])
app = create_app(data / "archive", data / "state", data / "secrets", data / "import",
                 drive_transport=FakeGoogle().transport)
uvicorn.run(app, host="127.0.0.1", port=8081, access_log=False)
