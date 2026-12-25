"""Chapter 7: Containerized System Info & Health API.

Reimplements Packt's Chapter 7 containerization example (dockerize.py)
using only the Python 3.11 standard library (http.server.ThreadingHTTPServer)
so it requires zero external dependencies and stays lightweight in Docker
and on Windows 11.
"""

from __future__ import annotations

import html
import json
import math
import os
import platform
import socket
import sys
import time
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse


APP_NAME = "Python Parallel Assignment — System Info API"
APP_VERSION = "1.0.0"
STARTED_AT = time.monotonic()
MAX_COMPUTE_N = 200_000


def is_running_in_container() -> bool:
    """Detect common Linux container runtime markers."""
    return (
        Path("/.dockerenv").exists()
        or bool(os.environ.get("KUBERNETES_SERVICE_HOST"))
        or os.environ.get("RUNNING_IN_CONTAINER", "").lower() == "true"
    )


def get_os_label() -> str:
    if platform.system() == "Windows" and hasattr(sys, "getwindowsversion"):
        win_ver = sys.getwindowsversion()
        if win_ver.major == 10 and win_ver.build >= 22000:
            return f"Windows 11 (build {win_ver.build})"
    return f"{platform.system()} {platform.release()}"


def count_primes_up_to(limit: int) -> int:
    """Lightweight prime counter for the /compute endpoint demo."""
    count = 0
    for n in range(2, limit + 1):
        if n in (2, 3):
            count += 1
            continue
        if n % 2 == 0 or n % 3 == 0:
            continue
        is_prime = True
        d = 5
        root = math.isqrt(n)
        while d <= root:
            if n % d == 0 or n % (d + 2) == 0:
                is_prime = False
                break
            d += 6
        if is_prime:
            count += 1
    return count


def build_system_info() -> dict[str, Any]:
    return {
        "service": APP_NAME,
        "version": APP_VERSION,
        "hostname": socket.gethostname(),
        "pid": os.getpid(),
        "python_version": platform.python_version(),
        "os": get_os_label(),
        "logical_cpus": os.cpu_count(),
        "in_container": is_running_in_container(),
        "uptime_seconds": round(time.monotonic() - STARTED_AT, 2),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }


def render_home_page(info: dict[str, Any]) -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>{html.escape(APP_NAME)}</title>
  <style>
    body {{ font-family: system-ui, -apple-system, sans-serif; max-width: 720px; margin: 2.5rem auto; padding: 0 1rem; color: #1f2937; }}
    .card {{ border: 1px solid #d1d5db; border-radius: 8px; padding: 1.25rem 1.5rem; background: #f9fafb; }}
    dt {{ font-weight: 600; color: #374151; }}
    dd {{ margin: 0 0 0.65rem 0; font-family: ui-monospace, monospace; }}
    a {{ color: #2563eb; text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    ul {{ padding-left: 1.25rem; }}
  </style>
</head>
<body>
  <h1>{html.escape(APP_NAME)}</h1>
  <div class="card">
    <dl>
      <dt>Version</dt><dd>{html.escape(info['version'])}</dd>
      <dt>Hostname</dt><dd>{html.escape(info['hostname'])}</dd>
      <dt>Process ID</dt><dd>{info['pid']}</dd>
      <dt>Python / OS</dt><dd>{html.escape(info['python_version'])} / {html.escape(info['os'])}</dd>
      <dt>Logical CPUs</dt><dd>{info['logical_cpus']}</dd>
      <dt>Running in Container</dt><dd>{info['in_container']}</dd>
      <dt>Uptime</dt><dd>{info['uptime_seconds']} s</dd>
    </dl>
  </div>
  <h2>JSON Endpoints</h2>
  <ul>
    <li><a href="/health">/health</a> — Container health check</li>
    <li><a href="/system">/system</a> — Host &amp; runtime metadata</li>
    <li><a href="/compute?n=50000">/compute?n=50000</a> — Lightweight prime-counting workload</li>
  </ul>
</body>
</html>
"""


class ServiceHandler(BaseHTTPRequestHandler):
    """Thread-safe HTTP request handler for the containerized API."""

    def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, status: HTTPStatus, content: str) -> None:
        body = content.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/":
            self._send_html(HTTPStatus.OK, render_home_page(build_system_info()))
            return

        if path == "/health":
            self._send_json(
                HTTPStatus.OK,
                {
                    "status": "healthy",
                    "pid": os.getpid(),
                    "uptime_seconds": round(time.monotonic() - STARTED_AT, 2),
                },
            )
            return

        if path == "/system":
            self._send_json(HTTPStatus.OK, build_system_info())
            return

        if path == "/compute":
            query = parse_qs(parsed.query)
            raw_n = query.get("n", ["50000"])[0]
            try:
                limit = int(raw_n)
            except ValueError:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Parameter 'n' must be an integer."})
                return

            if limit < 2 or limit > MAX_COMPUTE_N:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"error": f"Parameter 'n' must be between 2 and {MAX_COMPUTE_N}."},
                )
                return

            started = time.perf_counter()
            primes = count_primes_up_to(limit)
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            self._send_json(
                HTTPStatus.OK,
                {
                    "n": limit,
                    "primes_found": primes,
                    "elapsed_ms": elapsed_ms,
                    "hostname": socket.gethostname(),
                    "pid": os.getpid(),
                },
            )
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Route not found: {path}"})

    def log_message(self, format: str, *args: Any) -> None:
        if os.environ.get("QUIET_LOGS", "").lower() == "true":
            return
        super().log_message(format, *args)


def create_server(host: str, port: int) -> ThreadingHTTPServer:
    return ThreadingHTTPServer((host, port), ServiceHandler)


def main() -> None:
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "5000"))
    server = create_server(host, port)
    print(f"{APP_NAME} v{APP_VERSION} listening on http://{host}:{port} (PID {os.getpid()})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
