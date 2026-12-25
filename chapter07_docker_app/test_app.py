"""Local verification test suite for the Chapter 7 containerized Python API."""

from __future__ import annotations

import json
import os
import threading
import urllib.error
import urllib.request

from app import create_server


def fetch(url: str) -> tuple[int, str]:
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            return resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8")


def main() -> None:
    os.environ["QUIET_LOGS"] = "true"
    server = create_server("127.0.0.1", 0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    base = f"http://127.0.0.1:{port}"
    print(f"Testing Chapter 7 API at {base} ...\n")

    try:
        # 1. Home HTML page
        code, body = fetch(f"{base}/")
        assert code == 200 and "System Info API" in body, f"GET / failed: {code}"
        print(f"  [PASS] GET /                -> HTTP {code} (HTML dashboard)")

        # 2. Health check
        code, body = fetch(f"{base}/health")
        health = json.loads(body)
        assert code == 200 and health["status"] == "healthy", f"GET /health failed: {code} {body}"
        print(f"  [PASS] GET /health          -> HTTP {code} {json.dumps(health)}")

        # 3. System info
        code, body = fetch(f"{base}/system")
        sys_info = json.loads(body)
        assert code == 200 and sys_info["python_version"], f"GET /system failed: {code} {body}"
        print(f"  [PASS] GET /system          -> HTTP {code} (host={sys_info['hostname']}, py={sys_info['python_version']}, cpus={sys_info['logical_cpus']})")

        # 4. Compute endpoint (prime count up to 10,000 == 1,229)
        code, body = fetch(f"{base}/compute?n=10000")
        comp = json.loads(body)
        assert code == 200 and comp["primes_found"] == 1229, f"GET /compute failed: {code} {body}"
        print(f"  [PASS] GET /compute?n=10000 -> HTTP {code} {json.dumps(comp)}")

        # 5. Invalid parameter handling
        code, body = fetch(f"{base}/compute?n=abc")
        assert code == 400, f"Expected 400, got {code}"
        print(f"  [PASS] GET /compute?n=abc   -> HTTP {code} (validation error)")

        # 6. Unknown route handling
        code, body = fetch(f"{base}/missing")
        assert code == 404, f"Expected 404, got {code}"
        print(f"  [PASS] GET /missing         -> HTTP {code} (not found)")

        print("\nAll 6 endpoint checks PASSED.")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3.0)


if __name__ == "__main__":
    main()
