# Chapter 1 — Parallel Task Performance Comparer

## Original Concept
In the Packt repository (`Chapter01/`), the comparison scripts are:
- `serial_test.py` — runs `do_something(size, out_list)` sequentially 10 times.
- `multithreading_test.py` — attempts to benchmark `threading.Thread`.
- `multiprocessing_test.py` — spawns 10 `multiprocessing.Process` workers.
- `do_something.py` — fills a list with random floats (`random.random()`).

> **Bug noticed in the original repo:** `Chapter01/multithreading_test.py` line 12 calls `threading.Thread(target=do_something(size, out_list))`, which executes `do_something` immediately on the main thread instead of passing `target=do_something, args=(size, out_list)`.

## Modifications & Features
- Replaced the random-list filler with two realistic business workloads in [`workload.py`](workload.py):
  - **CPU-bound:** Chained SHA-256 invoice signature hashing (`process_cpu_batch`).
  - **I/O-bound:** Simulated external API latency + JSON invoice parsing (`process_io_batch`).
- Fixed thread invocation to properly pass `target=` and `args=`.
- Replaced wave-by-wave process spawning with a reusable pool of `max_workers` persistent `multiprocessing.Process` workers fed via `multiprocessing.Queue` (reducing Windows process startup overhead and showing genuine CPU speedup).
- Verified identical output checksums/totals across all three execution modes (`PASS`/`FAIL`).
- Printed unique OS process IDs (`PIDs`) and thread IDs (`TIDs`) to prove multi-core vs single-process execution.
- Detected Windows 11 accurately via `sys.getwindowsversion().build >= 22000`.

## Files
- [`workload.py`](workload.py) — CPU-bound and I/O-bound task definitions.
- [`comparer.py`](comparer.py) — Benchmark runner, verification logic, and CLI.

## How to Run
```powershell
python chapter01_performance_comparer\comparer.py
```

Optional flags:
```powershell
python chapter01_performance_comparer\comparer.py --batches 8 --workers 4 --cpu-iterations 400000 --io-delay 0.25
```

## Sample Output (Executed on Windows 11, Python 3.11.9, i7-8665U)
```text
Parallel Task Performance Comparer (Chapter 1)
Python 3.11.9 | OS: Windows 11 (build 26300) | Logical CPUs: 8

=== CPU-Bound Workload (Iterated SHA-256 Invoice Hashing) ===
Batches: 8 | Max concurrent workers: 4
Mode                 Time (s)    Speedup   PIDs   TIDs    Match
---------------------------------------------------------------
Serial                  3.413      1.00x      1      1     PASS
Multithreading          3.239      1.05x      1      8     PASS
Multiprocessing         1.643      2.08x      4      4     PASS

=== I/O-Bound Workload (Simulated API Latency + JSON Parsing) ===
Batches: 8 | Max concurrent workers: 4
Mode                 Time (s)    Speedup   PIDs   TIDs    Match
---------------------------------------------------------------
Serial                  2.024      1.00x      1      1     PASS
Multithreading          0.506      4.00x      1      8     PASS
Multiprocessing         0.850      2.38x      4      4     PASS

Key Takeaway:
- CPU-bound: Multiprocessing achieved 2.08x vs Multithreading 1.05x (GIL limits threads).
- I/O-bound: Multithreading achieved 4.00x vs Multiprocessing 2.38x (both overlap wait times, threads have lower startup overhead).
```
