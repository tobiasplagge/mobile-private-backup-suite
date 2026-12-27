"""Outbound CONNECT proxy: the core may only reach the listed hosts on port 443.

TLS stays end to end between the core and the provider. This process holds no keys.
"""
import asyncio
import logging
import os
import re

ALLOWED = re.compile(
    r"www\.googleapis\.com|oauth2\.googleapis\.com"                      # Google Drive
    r"|idmsa\.apple\.com|setup\.icloud\.com|p\d+-ckdatabasews\.icloud\.com"  # iCloud sign-in and Photos
    r"|([a-z0-9-]+\.)+icloud-content\.com"                                # iCloud downloads
)


def allowed(request_line: str) -> str | None:
    parts = request_line.split()
    if len(parts) != 3 or parts[0] != "CONNECT":
        return None
    host, _, port = parts[1].rpartition(":")
    return host if ALLOWED.fullmatch(host) and port == "443" else None


async def _pipe(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
    except OSError:
        pass
    finally:
        writer.close()


async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 15)
        host = allowed(head.split(b"\r\n", 1)[0].decode("latin1"))
        if not host:
            writer.write(b"HTTP/1.1 403 Forbidden\r\n\r\n")
            writer.close()
            return
        upstream_reader, upstream_writer = await asyncio.wait_for(asyncio.open_connection(host, 443), 30)
    except (OSError, TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError):
        writer.close()
        return
    writer.write(b"HTTP/1.1 200 Connection established\r\n\r\n")
    await asyncio.gather(_pipe(reader, upstream_writer), _pipe(upstream_reader, writer))


async def serve(host: str, port: int) -> None:
    async with await asyncio.start_server(handle, host, port, limit=16384) as server:
        await server.serve_forever()


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    asyncio.run(serve(os.environ.get("IBS_EGRESS_HOST", "127.0.0.1"),
                      int(os.environ.get("IBS_EGRESS_PORT", "3128"))))


if __name__ == "__main__":
    main()
