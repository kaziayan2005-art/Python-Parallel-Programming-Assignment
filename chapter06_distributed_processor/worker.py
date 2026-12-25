"""TCP Worker Node for the Mini Distributed Task Processor (Chapter 6).

Listens on a TCP socket (building on Packt's Chapter06/socket/server.py),
executes assigned tasks, and responds with structured JSON results including
the worker ID, OS PID, listening port, and execution time.
"""

from __future__ import annotations

import argparse
import hashlib
import math
import os
import socket
import statistics
import time
from collections import Counter
from typing import Any

from protocol import recv_json, send_json


def _is_prime(n: int) -> bool:
    if n < 2:
        return False
    if n in (2, 3):
        return True
    if n % 2 == 0 or n % 3 == 0:
        return False
    limit = math.isqrt(n)
    d = 5
    while d <= limit:
        if n % d == 0 or n % (d + 2) == 0:
            return False
        d += 6
    return True


def execute_task(task_type: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Run one supported distributed task and return a compact JSON-safe result."""
    if task_type == "word_count":
        words = [w.strip(".,!?;:").lower() for w in payload["text"].split() if w.strip(".,!?;:")]
        counts = Counter(words)
        top_word, top_freq = counts.most_common(1)[0] if counts else ("", 0)
        return {"total_words": len(words), "unique_words": len(counts), "top_word": top_word, "top_freq": top_freq}

    if task_type == "matrix_stats":
        values = [float(v) for row in payload["matrix"] for v in row]
        return {
            "count": len(values),
            "min": round(min(values), 2),
            "max": round(max(values), 2),
            "mean": round(statistics.mean(values), 2),
            "sum": round(sum(values), 2),
        }

    if task_type == "hash_batch":
        iterations = int(payload.get("iterations", 50_000))
        digest = payload["seed"].encode("utf-8")
        for idx in range(iterations):
            digest = hashlib.sha256(digest + f":{idx}".encode("ascii")).digest()
        return {"iterations": iterations, "digest_prefix": digest.hex()[:12]}

    if task_type == "prime_count":
        start = int(payload["start"])
        end = int(payload["end"])
        count = sum(1 for n in range(start, end + 1) if _is_prime(n))
        return {"start": start, "end": end, "primes": count}

    raise ValueError(f"Unsupported task_type: {task_type}")


def run_worker_server(host: str, port: int, worker_id: str) -> None:
    """Serve TCP task requests until a SHUTDOWN control message is received."""
    pid = os.getpid()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((host, port))
        server.listen(16)
        actual_port = server.getsockname()[1]

        while True:
            conn, _ = server.accept()
            with conn:
                try:
                    req = recv_json(conn)
                except (ConnectionError, ValueError):
                    continue

                action = req.get("action", "EXECUTE")
                if action == "PING":
                    send_json(conn, {"status": "OK", "worker_id": worker_id, "pid": pid, "port": actual_port})
                    continue

                if action == "SHUTDOWN":
                    send_json(conn, {"status": "STOPPING", "worker_id": worker_id, "pid": pid})
                    break

                task_id = req.get("task_id", "unknown")
                task_type = req.get("task_type", "")
                payload = req.get("payload", {})
                started = time.perf_counter()
                try:
                    result = execute_task(task_type, payload)
                    response = {
                        "task_id": task_id,
                        "task_type": task_type,
                        "status": "OK",
                        "worker_id": worker_id,
                        "worker_pid": pid,
                        "worker_port": actual_port,
                        "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
                        "result": result,
                    }
                except Exception as exc:
                    response = {
                        "task_id": task_id,
                        "task_type": task_type,
                        "status": "ERROR",
                        "worker_id": worker_id,
                        "worker_pid": pid,
                        "worker_port": actual_port,
                        "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
                        "error": str(exc),
                    }
                send_json(conn, response)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Start a TCP distributed task worker node.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5011, help="Bind port (default: 5011)")
    parser.add_argument("--worker-id", default="worker-1", help="Worker identifier")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    print(f"[{args.worker_id}] Listening on {args.host}:{args.port} (PID {os.getpid()})")
    run_worker_server(args.host, args.port, args.worker_id)
