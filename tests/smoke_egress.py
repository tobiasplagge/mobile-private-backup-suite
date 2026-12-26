"""Runs inside the core container: no direct internet, and the proxy refuses foreign hosts."""
import socket

try:
    socket.create_connection(("1.1.1.1", 443), 5)
except OSError:
    pass
else:
    raise SystemExit("core can reach the internet directly")

with socket.create_connection(("egress", 3128), 10) as proxy:
    proxy.sendall(b"CONNECT example.com:443 HTTP/1.1\r\n\r\n")
    if not proxy.recv(100).startswith(b"HTTP/1.1 403"):
        raise SystemExit("egress proxy did not refuse a foreign host")
print("egress restrictions hold")
