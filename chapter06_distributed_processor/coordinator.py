"""TCP Coordinator Node for the Mini Distributed Task Processor (Chapter 6).

Accepts client task batches over TCP, dispatches each task concurrently across
registered TCP worker nodes using round-robin load balancing with retry failover,
and returns aggregated results back to the client.
"""

from __future__ import annotations

import argparse
import os
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from protocol import recv_json, rpc_call, send_json


def parse_worker_list(raw_workers: str) -> list[tuple[str, int]]:
    endpoints: list[tuple[str, int]] = []
    for entry in raw_workers.split(","):
        entry = entry.strip()
        if not entry:
            continue
        host, port_str = entry.rsplit(":", 1)
        endpoints.append((host, int(port_str)))
    return endpoints


def dispatch_single_task(
    task: dict[str, Any],
    workers: list[tuple[str, int]],
    start_index: int,
) -> dict[str, Any]:
    """Send a task to its assigned worker, failing over to remaining workers if needed."""
    last_error = "No workers available"
    for offset in range(len(workers)):
        host, port = workers[(start_index + offset) % len(workers)]
        try:
            response = rpc_call(host, port, {"action": "EXECUTE", **task}, timeout=15.0)
            if offset > 0:
                response["failover_attempts"] = offset
            return response
        except OSError as exc:
            last_error = f"{host}:{port} -> {exc}"

    return {
        "task_id": task.get("task_id", "unknown"),
        "task_type": task.get("task_type", ""),
        "status": "ERROR",
        "error": f"All workers failed. Last error: {last_error}",
    }


def run_coordinator(host: str, port: int, workers: list[tuple[str, int]]) -> None:
    """Listen for client requests and fan tasks out to TCP worker nodes."""
    rr_lock = threading.Lock()
    rr_index = 0

    def next_start_index() -> int:
        nonlocal rr_index
        with rr_lock:
            idx = rr_index % len(workers)
            rr_index += 1
            return idx

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((host, port))
        server.listen(16)

        while True:
            conn, _ = server.accept()
            with conn:
                try:
                    req = recv_json(conn)
                except (ConnectionError, ValueError):
                    continue

                action = req.get("action", "SUBMIT_BATCH")
                if action == "PING":
                    send_json(
                        conn,
                        {
                            "status": "OK",
                            "coordinator_pid": os.getpid(),
                            "workers": [f"{h}:{p}" for h, p in workers],
                        },
                    )
                    continue

                if action == "SHUTDOWN":
                    worker_statuses = []
                    for wh, wp in workers:
                        try:
                            worker_statuses.append(rpc_call(wh, wp, {"action": "SHUTDOWN"}, timeout=5.0))
                        except OSError as exc:
                            worker_statuses.append({"worker": f"{wh}:{wp}", "error": str(exc)})
                    send_json(conn, {"status": "STOPPING", "workers": worker_statuses})
                    break

                tasks = req.get("tasks", [])
                started = time.perf_counter()
                results: list[dict[str, Any]] = []
                with ThreadPoolExecutor(max_workers=max(1, len(workers))) as executor:
                    futures = [
                        executor.submit(dispatch_single_task, task, workers, next_start_index())
                        for task in tasks
                    ]
                    for future in as_completed(futures):
                        results.append(future.result())

                results.sort(key=lambda item: item.get("task_id", ""))
                elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
                send_json(
                    conn,
                    {
                        "status": "OK",
                        "coordinator_pid": os.getpid(),
                        "total_tasks": len(tasks),
                        "completed_ok": sum(1 for r in results if r.get("status") == "OK"),
                        "elapsed_ms": elapsed_ms,
                        "results": results,
                    },
                )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Start the TCP task coordinator.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=5000, help="Bind port (default: 5000)")
    parser.add_argument(
        "--workers",
        default="127.0.0.1:5011,127.0.0.1:5012,127.0.0.1:5013",
        help="Comma-separated worker host:port list",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    worker_list = parse_worker_list(args.workers)
    print(f"[coordinator] Listening on {args.host}:{args.port} (PID {os.getpid()}) -> {worker_list}")
    run_coordinator(args.host, args.port, worker_list)
