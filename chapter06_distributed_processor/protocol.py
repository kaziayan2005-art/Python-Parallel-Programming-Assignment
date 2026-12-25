"""Shared newline-delimited JSON protocol helpers over TCP sockets."""

from __future__ import annotations

import json
import socket
from typing import Any


def send_json(sock: socket.socket, payload: dict[str, Any]) -> None:
    """Serialize a dict as UTF-8 JSON terminated by a newline and send it."""
    raw = (json.dumps(payload) + "\n").encode("utf-8")
    sock.sendall(raw)


def recv_json(sock: socket.socket) -> dict[str, Any]:
    """Read a single newline-delimited JSON message from a TCP socket."""
    chunks: list[bytes] = []
    while True:
        chunk = sock.recv(4096)
        if not chunk:
            break
        newline_pos = chunk.find(b"\n")
        if newline_pos != -1:
            chunks.append(chunk[:newline_pos])
            break
        chunks.append(chunk)

    raw = b"".join(chunks).decode("utf-8").strip()
    if not raw:
        raise ConnectionError("Connection closed before a JSON message was received.")
    return json.loads(raw)


def rpc_call(host: str, port: int, payload: dict[str, Any], timeout: float = 15.0) -> dict[str, Any]:
    """Open a short-lived TCP connection, send one JSON request, and return the response."""
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.settimeout(timeout)
        send_json(sock, payload)
        return recv_json(sock)
