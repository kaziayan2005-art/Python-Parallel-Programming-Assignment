# Chapter 3 — Parallel Prime Number Analyzer

## Original Concept
In the Packt repository (`Chapter03/`):
- `process_pool.py` — demonstrates process-based parallelism by mapping `function_square` across `range(0, 100)` using `multiprocessing.Pool(processes=4)` and `pool.map()`.

## Modifications & Features
- Replaced the trivial square function with a practical CPU-intensive **prime number range analyzer** (`analyze_chunk`).
- Splits `[start, end]` evenly into contiguous chunks (`make_chunks`) and distributes them across a `multiprocessing.Pool` via `pool.map()`.
- Computes:
  - Total prime count and sum of primes.
  - **Twin prime pairs** (including pairs spanning chunk boundaries).
  - **Largest prime gap** and the exact prime pair bounding it (including cross-boundary gaps).
  - Last-digit distribution (`1`, `3`, `7`, `9`) for primes excluding `2` and `5`.
- Records the OS worker PID per chunk to prove true multi-process execution.
- Compares serial execution against `Pool` execution and verifies exact result equality (`PASS`/`FAIL`).

## Files
- [`analyzer.py`](analyzer.py) — Parallel prime analyzer CLI and serial baseline comparator.

## How to Run
```powershell
python chapter03_prime_analyzer\analyzer.py
```

Optional flags:
```powershell
python chapter03_prime_analyzer\analyzer.py --start 1 --end 1200000 --processes 4 --chunks 12
```

## Sample Output (Executed on Windows 11, Python 3.11.9, i7-8665U)
```text
Parallel Prime Number Analyzer (Chapter 3)
Range: 1 to 1,200,000 | Chunks: 12 | Pool workers: 4

Performance Comparison:
  Serial time   : 1.957 s (1 process)
  Pool time     : 1.008 s (4 worker PIDs)
  Speedup       : 1.94x
  Result match  : PASS

Prime Analysis Summary:
  Total primes  : 92,938
  Sum of primes : 53,433,406,131
  Twin primes   : 9,599
  Largest gap   : 114 (between 492,113 and 492,227)

Last-Digit Distribution (primes excluding 2 and 5):
  Ends with 1   : 23,224
  Ends with 3   : 23,241
  Ends with 7   : 23,246
  Ends with 9   : 23,225

Chunks Processed per Worker PID:
  PID 9408      : 3 chunk(s)
  PID 10956     : 3 chunk(s)
  PID 13588     : 3 chunk(s)
  PID 19660     : 3 chunk(s)
```
