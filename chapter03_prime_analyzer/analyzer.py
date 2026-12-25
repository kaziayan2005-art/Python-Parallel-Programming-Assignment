"""Chapter 3: Parallel Prime Number Analyzer.

Reimplements Packt's Chapter 3 process-pool example (process_pool.py)
using multiprocessing.Pool.map to analyze large numeric ranges in parallel
for prime counts, sums, twin primes, largest prime gap, and digit distribution.
"""

from __future__ import annotations

import argparse
import math
import multiprocessing
import os
import time
from collections import Counter
from typing import Any


def is_prime(n: int) -> bool:
    """Fast deterministic trial-division primality test (6k +/- 1 optimization)."""
    if n < 2:
        return False
    if n in (2, 3):
        return True
    if n % 2 == 0 or n % 3 == 0:
        return False
    limit = math.isqrt(n)
    divisor = 5
    while divisor <= limit:
        if n % divisor == 0 or n % (divisor + 2) == 0:
            return False
        divisor += 6
    return True


def analyze_chunk(bounds: tuple[int, int]) -> dict[str, Any]:
    """Analyze all integers in [start, end] and return prime statistics."""
    start, end = bounds
    primes_count = 0
    prime_sum = 0
    twin_primes = 0
    first_prime: int | None = None
    last_prime: int | None = None
    largest_gap = (0, None, None)  # (gap_size, p1, p2)
    last_digit_counts: Counter[int] = Counter()

    for num in range(max(2, start), end + 1):
        if not is_prime(num):
            continue
        if first_prime is None:
            first_prime = num
        if last_prime is not None:
            gap = num - last_prime
            if gap == 2:
                twin_primes += 1
            if gap > largest_gap[0]:
                largest_gap = (gap, last_prime, num)
        primes_count += 1
        prime_sum += num
        last_digit_counts[num % 10] += 1
        last_prime = num

    return {
        "start": start,
        "end": end,
        "pid": os.getpid(),
        "count": primes_count,
        "sum": prime_sum,
        "twin_primes": twin_primes,
        "first_prime": first_prime,
        "last_prime": last_prime,
        "largest_gap": largest_gap,
        "last_digits": dict(last_digit_counts),
    }


def make_chunks(start: int, end: int, num_chunks: int) -> list[tuple[int, int]]:
    """Split [start, end] into evenly sized contiguous ranges."""
    total = end - start + 1
    actual_chunks = max(1, min(num_chunks, total))
    base_size, remainder = divmod(total, actual_chunks)
    chunks: list[tuple[int, int]] = []
    cursor = start
    for idx in range(actual_chunks):
        size = base_size + (1 if idx < remainder else 0)
        chunk_end = cursor + size - 1
        chunks.append((cursor, chunk_end))
        cursor = chunk_end + 1
    return chunks


def aggregate_results(chunk_results: list[dict[str, Any]]) -> dict[str, Any]:
    """Merge ordered chunk statistics, including prime pairs across chunk boundaries."""
    ordered = sorted(chunk_results, key=lambda item: item["start"])
    total_count = 0
    total_sum = 0
    twin_primes = 0
    largest_gap = (0, None, None)
    last_digits: Counter[int] = Counter()
    pid_counts: Counter[int] = Counter()
    prev_last_prime: int | None = None

    for chunk in ordered:
        total_count += chunk["count"]
        total_sum += chunk["sum"]
        twin_primes += chunk["twin_primes"]
        last_digits.update(chunk["last_digits"])
        pid_counts[chunk["pid"]] += 1

        if chunk["largest_gap"][0] > largest_gap[0]:
            largest_gap = chunk["largest_gap"]

        # Check cross-boundary prime pair between previous chunk's end and this chunk's start.
        if prev_last_prime is not None and chunk["first_prime"] is not None:
            boundary_gap = chunk["first_prime"] - prev_last_prime
            if boundary_gap == 2:
                twin_primes += 1
            if boundary_gap > largest_gap[0]:
                largest_gap = (boundary_gap, prev_last_prime, chunk["first_prime"])

        if chunk["last_prime"] is not None:
            prev_last_prime = chunk["last_prime"]

    return {
        "count": total_count,
        "sum": total_sum,
        "twin_primes": twin_primes,
        "largest_gap": largest_gap,
        "last_digits": dict(last_digits),
        "pid_counts": dict(pid_counts),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Analyze prime numbers in parallel using multiprocessing.Pool."
    )
    parser.add_argument("--start", type=int, default=1, help="Range start (inclusive)")
    parser.add_argument("--end", type=int, default=1_200_000, help="Range end (inclusive)")
    parser.add_argument("--processes", type=int, default=4, help="Pool worker process count")
    parser.add_argument("--chunks", type=int, default=12, help="Number of range chunks")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.start < 1 or args.end < args.start:
        raise SystemExit("ERROR: Require 1 <= start <= end.")

    chunks = make_chunks(args.start, args.end, args.chunks)

    print("Parallel Prime Number Analyzer (Chapter 3)")
    print(
        f"Range: {args.start:,} to {args.end:,} | Chunks: {len(chunks)} "
        f"| Pool workers: {args.processes}"
    )

    # Serial baseline using the same chunk analyzer for fair comparison.
    t0 = time.perf_counter()
    serial_chunks = [analyze_chunk(bounds) for bounds in chunks]
    serial_time = time.perf_counter() - t0
    serial_stats = aggregate_results(serial_chunks)

    # Parallel execution using multiprocessing.Pool.map (matches Chapter 3 cookbook concept).
    t1 = time.perf_counter()
    with multiprocessing.Pool(processes=args.processes) as pool:
        parallel_chunks = pool.map(analyze_chunk, chunks)
    parallel_time = time.perf_counter() - t1
    parallel_stats = aggregate_results(parallel_chunks)

    matched = (
        serial_stats["count"] == parallel_stats["count"]
        and serial_stats["sum"] == parallel_stats["sum"]
        and serial_stats["twin_primes"] == parallel_stats["twin_primes"]
        and serial_stats["largest_gap"] == parallel_stats["largest_gap"]
    )

    speedup = serial_time / parallel_time if parallel_time > 0 else 0.0
    gap_size, gap_a, gap_b = parallel_stats["largest_gap"]

    print("\nPerformance Comparison:")
    print(f"  Serial time   : {serial_time:.3f} s (1 process)")
    print(f"  Pool time     : {parallel_time:.3f} s ({len(parallel_stats['pid_counts'])} worker PIDs)")
    print(f"  Speedup       : {speedup:.2f}x")
    print(f"  Result match  : {'PASS' if matched else 'FAIL'}")

    print("\nPrime Analysis Summary:")
    print(f"  Total primes  : {parallel_stats['count']:,}")
    print(f"  Sum of primes : {parallel_stats['sum']:,}")
    print(f"  Twin primes   : {parallel_stats['twin_primes']:,}")
    print(f"  Largest gap   : {gap_size} (between {gap_a:,} and {gap_b:,})")

    print("\nLast-Digit Distribution (primes excluding 2 and 5):")
    for digit in (1, 3, 7, 9):
        print(f"  Ends with {digit}   : {parallel_stats['last_digits'].get(digit, 0):,}")

    print("\nChunks Processed per Worker PID:")
    for pid, count in sorted(parallel_stats["pid_counts"].items()):
        print(f"  PID {pid:<10}: {count} chunk(s)")

    if not matched:
        raise SystemExit("ERROR: Serial and parallel prime statistics did not match!")


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
