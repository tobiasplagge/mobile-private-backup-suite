"""TLS gateway: serves the GUI and forwards /api to the core. It holds no archive keys."""
import logging
import os
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, RedirectResponse, StreamingResponse
from starlette.background import BackgroundTask
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .tls import ensure_certificate

FORWARD_REQUEST = ("cookie", "content-type", "x-csrf-token", "range", "accept")
FORWARD_RESPONSE = ("content-type", "content-length", "content-range", "content-disposition",
                    "content-security-policy", "accept-ranges", "set-cookie")
CSP = ("default-src 'self'; img-src 'self'; media-src 'self'; frame-ancestors 'none'; "
       "base-uri 'none'; form-action 'self'; object-src 'none'")
MAX_BODY = 64 * 1024


def create_gateway(core_url: str, static: Path, hosts: list[str],
                   transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    core = httpx.AsyncClient(base_url=core_url, transport=transport,
                             timeout=httpx.Timeout(10, read=600), trust_env=False)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await core.aclose()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):  # type: ignore[no-untyped-def]
        response = await call_next(request)
        response.headers.setdefault("Content-Security-Policy", CSP)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        return response

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)

    @app.api_route("/api/{path:path}", methods=["GET", "POST"])
    async def proxy(path: str, request: Request) -> Response:
        body = bytearray()
        async for part in request.stream():
            body += part
            if len(body) > MAX_BODY:
                return Response("Anfrage zu groß", 413)
        headers = {k: request.headers[k] for k in FORWARD_REQUEST if k in request.headers}
        headers["x-ibs-client"] = request.client.host if request.client else "unknown"
        target = httpx.URL(path=request.url.path, query=request.url.query.encode())
        try:
            upstream = await core.send(core.build_request(request.method, target, headers=headers,
                                                          content=bytes(body)), stream=True)
        except httpx.HTTPError:
            return Response("Sicherungsdienst nicht erreichbar", 502)
        result = StreamingResponse(upstream.aiter_raw(), upstream.status_code,
                                   background=BackgroundTask(upstream.aclose))
        for name, value in upstream.headers.multi_items():
            if name in FORWARD_RESPONSE:
                result.headers.append(name, value)
        return result

    @app.get("/{path:path}")
    async def gui(path: str) -> Response:
        root = static.resolve()
        file = (root / path).resolve()
        if not file.is_relative_to(root) or not file.is_file():
            file = root / "index.html"
        if not file.is_file():
            return Response("GUI ist nicht gebaut (apps/web: npm run build)", 503)
        return FileResponse(file)

    return app


def redirect_app(hosts: list[str], https_port: int) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)

    @app.get("/{path:path}")
    async def redirect(path: str, request: Request) -> RedirectResponse:
        return RedirectResponse(str(request.url.replace(scheme="https", port=https_port)), 308)

    return app


def main() -> None:
    import uvicorn

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    for noisy in ("httpx", "httpcore"):  # they log full URLs including file names
        logging.getLogger(noisy).setLevel(logging.WARNING)
    env = os.environ.get
    hosts = [h.strip() for h in env("IBS_HOSTNAMES", "localhost,127.0.0.1").split(",") if h.strip()]
    cert, key, fingerprint = ensure_certificate(Path(env("IBS_TLS", "data/tls")), hosts)
    logging.getLogger("ibs.web").info("Zertifikat SHA-256 %s", fingerprint)
    bind = env("IBS_BIND", "127.0.0.1")
    port = int(env("IBS_HTTPS_PORT", "8443"))
    if env("IBS_HTTP_PORT"):
        redirect = uvicorn.Server(uvicorn.Config(
            redirect_app(hosts, int(env("IBS_PUBLIC_HTTPS_PORT", str(port)))), host=bind,
            port=int(env("IBS_HTTP_PORT", "8080")), access_log=False))
        threading.Thread(target=redirect.run, daemon=True).start()
    app = create_gateway(env("IBS_CORE_URL", "http://127.0.0.1:8081"),
                         Path(env("IBS_STATIC", "apps/web/dist")), hosts)
    uvicorn.run(app, host=bind, port=port, ssl_certfile=str(cert), ssl_keyfile=str(key),
                access_log=False, server_header=False)


if __name__ == "__main__":
    main()
