"""TCP Client for submitting task batches to the Mini Distributed Task Processor."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from protocol import rpc_call


def build_sample_tasks() -> list[dict[str, Any]]:
    """Create a realistic mixed batch of 12 distributed tasks."""
    return [
        {"task_id": "T01", "task_type": "word_count", "payload": {"text": "Distributed systems scale reliably when distributed workers share load cleanly."}},
        {"task_id": "T02", "task_type": "matrix_stats", "payload": {"matrix": [[120.5, 98.0, 145.2], [87.4, 210.0, 134.8]]}},
        {"task_id": "T03", "task_type": "hash_batch", "payload": {"seed": "audit-log-chunk-1", "iterations": 60_000}},
        {"task_id": "T04", "task_type": "prime_count", "payload": {"start": 100_000, "end": 160_000}},
        {"task_id": "T05", "task_type": "word_count", "payload": {"text": "TCP sockets carry JSON tasks from client to coordinator and workers."}},
        {"task_id": "T06", "task_type": "matrix_stats", "payload": {"matrix": [[42, 61, 55], [73, 49, 88], [64, 52, 70]]}},
        {"task_id": "T07", "task_type": "hash_batch", "payload": {"seed": "audit-log-chunk-2", "iterations": 60_000}},
        {"task_id": "T08", "task_type": "prime_count", "payload": {"start": 160_001, "end": 220_000}},
        {"task_id": "T09", "task_type": "word_count", "payload": {"text": "Worker nodes execute tasks in separate processes for true parallel throughput."}},
        {"task_id": "T10", "task_type": "matrix_stats", "payload": {"matrix": [[310.0, 295.5], [402.0, 380.2], [289.9, 341.1]]}},
        {"task_id": "T11", "task_type": "hash_batch", "payload": {"seed": "audit-log-chunk-3", "iterations": 60_000}},
        {"task_id": "T12", "task_type": "prime_count", "payload": {"start": 220_001, "end": 280_000}},
    ]


def submit_tasks(
    coord_host: str,
    coord_port: int,
    tasks: list[dict[str, Any]],
) -> dict[str, Any]:
    return rpc_call(coord_host, coord_port, {"action": "SUBMIT_BATCH", "tasks": tasks}, timeout=30.0)


def print_response(response: dict[str, Any]) -> None:
    print(
        f"\nCoordinator PID: {response['coordinator_pid']} | "
        f"Tasks OK: {response['completed_ok']}/{response['total_tasks']} | "
        f"Batch time: {response['elapsed_ms']:.2f} ms\n"
    )
    header = f"{'Task':<6} {'Type':<14} {'Worker':<10} {'PID':>7} {'Port':>6} {'Time (ms)':>10}  Result"
    print(header)
    print("-" * len(header) + "-" * 24)
    for item in response["results"]:
        result_str = json.dumps(item.get("result", item.get("error", "")))
        print(
            f"{item['task_id']:<6} {item['task_type']:<14} {item.get('worker_id', '-'):<10} "
            f"{item.get('worker_pid', 0):>7} {item.get('worker_port', 0):>6} "
            f"{item.get('elapsed_ms', 0.0):>10.2f}  {result_str}"
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Submit a sample task batch to the coordinator.")
    parser.add_argument("--host", default="127.0.0.1", help="Coordinator host")
    parser.add_argument("--port", type=int, default=5000, help="Coordinator port")
    parser.add_argument("--report", type=Path, default=None, help="Optional JSON report path")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    resp = submit_tasks(args.host, args.port, build_sample_tasks())
    print_response(resp)
    if args.report:
        args.report.write_text(json.dumps(resp, indent=2), encoding="utf-8")
        print(f"\nJSON report written to: {args.report.resolve()}")
