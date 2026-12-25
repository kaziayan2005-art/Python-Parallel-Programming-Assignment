"""Self-contained demo launcher for the Mini Distributed Task Processor (Chapter 6).

Spawns 3 independent TCP worker processes + 1 TCP coordinator process on localhost,
waits for readiness via PING, submits a 12-task batch from the client, displays
the distributed execution table, saves task_results.json, and shuts everything down cleanly.
"""

from __future__ import annotations

import json
import multiprocessing
import time
from collections import Counter
from pathlib import Path

from client import build_sample_tasks, print_response, submit_tasks
from coordinator import run_coordinator
from protocol import rpc_call
from worker import run_worker_server


HOST = "127.0.0.1"
COORD_PORT = 5050
WORKER_SPECS = [
    ("worker-1", 5051),
    ("worker-2", 5052),
    ("worker-3", 5053),
]


def wait_until_ready(host: str, port: int, timeout: float = 10.0) -> None:
    deadline = time.perf_counter() + timeout
    while time.perf_counter() < deadline:
        try:
            resp = rpc_call(host, port, {"action": "PING"}, timeout=1.0)
            if resp.get("status") == "OK":
                return
        except OSError:
            time.sleep(0.1)
    raise TimeoutError(f"Service at {host}:{port} did not become ready within {timeout}s.")


def main() -> None:
    report_path = Path(__file__).resolve().parent / "task_results.json"
    worker_endpoints = [(HOST, port) for _, port in WORKER_SPECS]

    worker_procs = [
        multiprocessing.Process(
            target=run_worker_server,
            args=(HOST, port, worker_id),
            name=worker_id,
        )
        for worker_id, port in WORKER_SPECS
    ]
    coord_proc = multiprocessing.Process(
        target=run_coordinator,
        args=(HOST, COORD_PORT, worker_endpoints),
        name="coordinator",
    )

    print("Mini Distributed Task Processor (Chapter 6)")
    print(f"Starting {len(worker_procs)} TCP worker nodes and 1 TCP coordinator on {HOST}...")

    try:
        for proc in worker_procs:
            proc.start()
        for _, port in WORKER_SPECS:
            wait_until_ready(HOST, port)

        coord_proc.start()
        wait_until_ready(HOST, COORD_PORT)

        tasks = build_sample_tasks()
        response = submit_tasks(HOST, COORD_PORT, tasks)
        print_response(response)

        worker_counts = Counter(item.get("worker_id", "unknown") for item in response["results"])
        print("\nLoad Distribution Across Worker Nodes:")
        for worker_id in sorted(worker_counts):
            print(f"  {worker_id:<10} : {worker_counts[worker_id]} task(s)")

        report_path.write_text(json.dumps(response, indent=2), encoding="utf-8")
        print(f"\nJSON report written to: {report_path}")
    finally:
        # Gracefully stop coordinator (which forwards SHUTDOWN to workers).
        try:
            rpc_call(HOST, COORD_PORT, {"action": "SHUTDOWN"}, timeout=5.0)
        except OSError:
            for _, port in WORKER_SPECS:
                try:
                    rpc_call(HOST, port, {"action": "SHUTDOWN"}, timeout=2.0)
                except OSError:
                    pass

        for proc in [coord_proc, *worker_procs]:
            if proc.is_alive():
                proc.join(timeout=5.0)
            if proc.is_alive():
                proc.terminate()
                proc.join(timeout=2.0)


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
