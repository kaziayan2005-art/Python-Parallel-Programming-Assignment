"""Chapter 1: Parallel Task Performance Comparer.

Reimplements and extends Packt's Chapter 1 comparison
(serial_test.py, multithreading_test.py, multiprocessing_test.py)
with both CPU-bound and I/O-bound practical workloads, proper thread
invocation, result verification, and process/thread ID reporting.
"""

from __future__ import annotations

import argparse
import multiprocessing
import os
import platform
import sys
import threading
import time
from typing import Any, Callable

from workload import process_cpu_batch, process_io_batch


TaskFunc = Callable[[int, Any], dict[str, Any]]


def run_serial(task_fn: TaskFunc, batch_ids: list[int], param: Any) -> tuple[float, list[dict[str, Any]]]:
    """Execute all batches sequentially on the main thread."""
    start = time.perf_counter()
    results = [task_fn(batch_id, param) for batch_id in batch_ids]
    elapsed = time.perf_counter() - start
    return elapsed, results


def _thread_worker(
    task_fn: TaskFunc,
    batch_id: int,
    param: Any,
    out_list: list[dict[str, Any]],
    lock: threading.Lock,
) -> None:
    result = task_fn(batch_id, param)
    with lock:
        out_list.append(result)


def run_multithreading(
    task_fn: TaskFunc, batch_ids: list[int], param: Any, max_workers: int
) -> tuple[float, list[dict[str, Any]]]:
    """Execute batches using threading.Thread in waves of up to max_workers."""
    start = time.perf_counter()
    results: list[dict[str, Any]] = []
    lock = threading.Lock()

    for offset in range(0, len(batch_ids), max_workers):
        wave = batch_ids[offset : offset + max_workers]
        threads = [
            threading.Thread(
                target=_thread_worker,
                args=(task_fn, batch_id, param, results, lock),
                name=f"WorkerThread-{batch_id}",
            )
            for batch_id in wave
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

    elapsed = time.perf_counter() - start
    return elapsed, results


def _process_worker(
    task_fn: TaskFunc,
    in_queue: multiprocessing.Queue,
    out_queue: multiprocessing.Queue,
) -> None:
    while True:
        item = in_queue.get()
        if item is None:
            break
        batch_id, param = item
        out_queue.put(task_fn(batch_id, param))


def run_multiprocessing(
    task_fn: TaskFunc, batch_ids: list[int], param: Any, max_workers: int
) -> tuple[float, list[dict[str, Any]]]:
    """Execute batches using a pool of max_workers multiprocessing.Process workers."""
    start = time.perf_counter()
    in_queue: multiprocessing.Queue = multiprocessing.Queue()
    out_queue: multiprocessing.Queue = multiprocessing.Queue()

    for batch_id in batch_ids:
        in_queue.put((batch_id, param))
    for _ in range(max_workers):
        in_queue.put(None)

    processes = [
        multiprocessing.Process(
            target=_process_worker,
            args=(task_fn, in_queue, out_queue),
            name=f"WorkerProc-{idx + 1}",
        )
        for idx in range(max_workers)
    ]
    for proc in processes:
        proc.start()

    results = [out_queue.get() for _ in batch_ids]
    for proc in processes:
        proc.join()

    elapsed = time.perf_counter() - start
    return elapsed, results


def canonical_results(results: list[dict[str, Any]]) -> list[tuple[int, str]]:
    return sorted((item["batch_id"], str(item["result"])) for item in results)


def summarize_benchmark(
    label: str,
    task_fn: TaskFunc,
    batch_ids: list[int],
    param: Any,
    workers: int,
) -> dict[str, Any]:
    """Run Serial, Multithreading, and Multiprocessing and print a summary table."""
    print(f"\n=== {label} ===")
    print(f"Batches: {len(batch_ids)} | Max concurrent workers: {workers}")

    serial_time, serial_res = run_serial(task_fn, batch_ids, param)
    thread_time, thread_res = run_multithreading(task_fn, batch_ids, param, workers)
    proc_time, proc_res = run_multiprocessing(task_fn, batch_ids, param, workers)

    expected = canonical_results(serial_res)
    thread_ok = canonical_results(thread_res) == expected
    proc_ok = canonical_results(proc_res) == expected

    rows = [
        ("Serial", serial_time, serial_res, True),
        ("Multithreading", thread_time, thread_res, thread_ok),
        ("Multiprocessing", proc_time, proc_res, proc_ok),
    ]

    header = f"{'Mode':<18} {'Time (s)':>10} {'Speedup':>10} {'PIDs':>6} {'TIDs':>6} {'Match':>8}"
    print(header)
    print("-" * len(header))
    for name, elapsed, res, matched in rows:
        speedup = serial_time / elapsed if elapsed > 0 else 0.0
        unique_pids = len({r["pid"] for r in res})
        unique_tids = len({r["tid"] for r in res})
        print(
            f"{name:<18} {elapsed:>10.3f} {speedup:>9.2f}x {unique_pids:>6} {unique_tids:>6} "
            f"{'PASS' if matched else 'FAIL':>8}"
        )

    return {
        "label": label,
        "serial_time": serial_time,
        "thread_time": thread_time,
        "proc_time": proc_time,
        "verified": thread_ok and proc_ok,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compare Serial, Multithreading, and Multiprocessing performance."
    )
    parser.add_argument("--batches", type=int, default=8, help="Number of task batches (default: 8)")
    parser.add_argument("--workers", type=int, default=4, help="Concurrent workers per wave (default: 4)")
    parser.add_argument(
        "--cpu-iterations",
        type=int,
        default=400_000,
        help="SHA-256 iterations per CPU batch (default: 400000)",
    )
    parser.add_argument(
        "--io-delay",
        type=float,
        default=0.25,
        help="Simulated I/O latency in seconds per batch (default: 0.25)",
    )
    return parser.parse_args()


def get_os_label() -> str:
    if platform.system() == "Windows" and hasattr(sys, "getwindowsversion"):
        win_ver = sys.getwindowsversion()
        if win_ver.major == 10 and win_ver.build >= 22000:
            return f"Windows 11 (build {win_ver.build})"
    return f"{platform.system()} {platform.release()}"


def main() -> None:
    args = parse_args()
    batch_ids = list(range(1, args.batches + 1))

    print("Parallel Task Performance Comparer (Chapter 1)")
    print(
        f"Python {platform.python_version()} | OS: {get_os_label()} "
        f"| Logical CPUs: {os.cpu_count()}"
    )

    cpu_summary = summarize_benchmark(
        "CPU-Bound Workload (Iterated SHA-256 Invoice Hashing)",
        process_cpu_batch,
        batch_ids,
        args.cpu_iterations,
        args.workers,
    )
    io_summary = summarize_benchmark(
        "I/O-Bound Workload (Simulated API Latency + JSON Parsing)",
        process_io_batch,
        batch_ids,
        args.io_delay,
        args.workers,
    )

    if not (cpu_summary["verified"] and io_summary["verified"]):
        raise SystemExit("ERROR: Result verification failed across execution modes.")

    print("\nKey Takeaway:")
    print(
        f"- CPU-bound: Multiprocessing achieved {cpu_summary['serial_time'] / cpu_summary['proc_time']:.2f}x "
        f"vs Multithreading {cpu_summary['serial_time'] / cpu_summary['thread_time']:.2f}x (GIL limits threads)."
    )
    print(
        f"- I/O-bound: Multithreading achieved {io_summary['serial_time'] / io_summary['thread_time']:.2f}x "
        f"vs Multiprocessing {io_summary['serial_time'] / io_summary['proc_time']:.2f}x "
        f"(both overlap wait times, threads have lower startup overhead)."
    )


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
