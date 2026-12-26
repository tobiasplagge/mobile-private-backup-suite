"""CI smoke test against the running Compose stack. Usage: smoke_container.py <nas-root>"""
import secrets
import ssl
import sys
import time
from pathlib import Path

import httpx

root = Path(sys.argv[1])


def wait_for(check, what: str):
    for _ in range(90):
        try:
            result = check()
        except (OSError, httpx.HTTPError):
            result = None
        if result:
            return result
        time.sleep(1)
    raise SystemExit(f"timeout: {what}")


context = wait_for(lambda: ssl.create_default_context(cafile=str(root / "tls" / "cert.pem")), "certificate")
client = httpx.Client(base_url="https://localhost:8443", verify=context)
wait_for(lambda: client.get("/api/status").status_code == 200, "GUI and core")
assert "<div id=\"root\">" in client.get("/").text

code = (root / "secrets" / "setup-code.txt").read_text()
done = client.post("/api/setup", json={"code": code, "username": "smoke",
                                       "password": secrets.token_urlsafe(18)}).raise_for_status().json()
client.headers["x-csrf-token"] = done["csrf"]
client.post("/api/recovery/confirm", json={"value": done["recovery_key"][-9:]}).raise_for_status()
client.post("/api/accounts", json={"name": "smoke", "source": "smoke"}).raise_for_status()


def finished(kind: str):
    run = client.get("/api/accounts").json()[0][kind]
    return run and run["result"]


assert wait_for(lambda: finished("last_run"), "backup") == "COMPLETE"
account = client.get("/api/accounts").json()[0]["id"]
client.post(f"/api/accounts/{account}/jobs/verify").raise_for_status()
assert wait_for(lambda: finished("last_verify"), "verify") == "COMPLETE"
print("container smoke test passed")
