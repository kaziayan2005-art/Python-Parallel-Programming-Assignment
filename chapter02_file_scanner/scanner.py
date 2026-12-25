"""Chapter 2: Multi-Threaded File Scanner.

Reimplements Packt's Chapter 2 producer-consumer example
(Threading_with_queue.py) combined with lock-protected shared state
(MyThreadClass_lock.py) as a practical directory scanner that searches
text files for configurable alert patterns.
"""

from __future__ import annotations

import argparse
import json
import os
import queue
import threading
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


TEXT_EXTENSIONS = {".log", ".py", ".ini", ".cfg", ".csv", ".md", ".txt", ".json"}
DEFAULT_PATTERNS = ["ERROR", "WARNING", "CRITICAL", "TODO"]
SENTINEL = None


@dataclass
class ScanResults:
    """Thread-safe container guarded by a threading.Lock."""

    lock: threading.Lock = field(default_factory=threading.Lock)
    files_scanned: int = 0
    total_lines: int = 0
    pattern_counts: Counter[str] = field(default_factory=Counter)
    thread_file_counts: Counter[str] = field(default_factory=Counter)
    matches: list[dict[str, Any]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def record_file(
        self,
        worker_name: str,
        lines_read: int,
        file_matches: list[dict[str, Any]],
        local_counts: Counter[str],
    ) -> None:
        with self.lock:
            self.files_scanned += 1
            self.total_lines += lines_read
            self.thread_file_counts[worker_name] += 1
            self.pattern_counts.update(local_counts)
            self.matches.extend(file_matches)

    def record_error(self, message: str) -> None:
        with self.lock:
            self.errors.append(message)


class FileProducer(threading.Thread):
    """Walks the target directory and enqueues candidate text files."""

    def __init__(
        self,
        root_dir: Path,
        task_queue: queue.Queue[Path | None],
        num_workers: int,
    ) -> None:
        super().__init__(name="FileProducer")
        self.root_dir = root_dir
        self.task_queue = task_queue
        self.num_workers = num_workers
        self.discovered_count = 0

    def run(self) -> None:
        for dirpath, _, filenames in os.walk(self.root_dir):
            for filename in sorted(filenames):
                file_path = Path(dirpath) / filename
                if file_path.suffix.lower() in TEXT_EXTENSIONS:
                    self.task_queue.put(file_path)
                    self.discovered_count += 1

        # Poison-pill sentinels guarantee clean worker shutdown (fixing the
        # infinite loop in the original cookbook example).
        for _ in range(self.num_workers):
            self.task_queue.put(SENTINEL)


class FileScannerWorker(threading.Thread):
    """Consumes file paths from the queue and scans lines for target patterns."""

    def __init__(
        self,
        worker_id: int,
        root_dir: Path,
        task_queue: queue.Queue[Path | None],
        patterns: list[str],
        results: ScanResults,
    ) -> None:
        super().__init__(name=f"ScannerWorker-{worker_id}")
        self.root_dir = root_dir
        self.task_queue = task_queue
        self.patterns = patterns
        self.results = results

    def _scan_file(self, file_path: Path) -> None:
        local_counts: Counter[str] = Counter()
        file_matches: list[dict[str, Any]] = []
        lines_read = 0
        rel_path = str(file_path.relative_to(self.root_dir))

        try:
            with file_path.open("r", encoding="utf-8", errors="replace") as handle:
                for line_no, raw_line in enumerate(handle, start=1):
                    lines_read += 1
                    upper_line = raw_line.upper()
                    for pattern in self.patterns:
                        if pattern in upper_line:
                            local_counts[pattern] += 1
                            file_matches.append(
                                {
                                    "file": rel_path,
                                    "line": line_no,
                                    "pattern": pattern,
                                    "worker": self.name,
                                    "text": raw_line.strip(),
                                }
                            )
            self.results.record_file(self.name, lines_read, file_matches, local_counts)
        except OSError as exc:
            self.results.record_error(f"{rel_path}: {exc}")

    def run(self) -> None:
        while True:
            item = self.task_queue.get()
            try:
                if item is SENTINEL:
                    break
                self._scan_file(item)
            finally:
                self.task_queue.task_done()


def run_scan(
    root_dir: Path,
    num_workers: int,
    patterns: list[str],
) -> tuple[ScanResults, int, float]:
    """Execute a producer-consumer multi-threaded scan."""
    start = time.perf_counter()
    task_queue: queue.Queue[Path | None] = queue.Queue(maxsize=32)
    results = ScanResults()

    producer = FileProducer(root_dir, task_queue, num_workers)
    workers = [
        FileScannerWorker(idx + 1, root_dir, task_queue, patterns, results)
        for idx in range(num_workers)
    ]

    producer.start()
    for worker in workers:
        worker.start()

    producer.join()
    task_queue.join()
    for worker in workers:
        worker.join()

    elapsed = time.perf_counter() - start
    return results, producer.discovered_count, elapsed


def parse_args() -> argparse.Namespace:
    default_dir = Path(__file__).resolve().parent / "sample_files"
    default_report = Path(__file__).resolve().parent / "scan_report.json"

    parser = argparse.ArgumentParser(
        description="Scan files concurrently using a Producer-Consumer thread queue."
    )
    parser.add_argument("--path", type=Path, default=default_dir, help="Directory to scan")
    parser.add_argument("--workers", type=int, default=4, help="Number of consumer threads")
    parser.add_argument(
        "--patterns",
        nargs="+",
        default=DEFAULT_PATTERNS,
        help="Case-insensitive patterns to search for",
    )
    parser.add_argument("--report", type=Path, default=default_report, help="Output JSON report path")
    parser.add_argument("--verbose", action="store_true", help="Print every matched line")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root_dir = args.path.resolve()
    patterns = [p.upper() for p in args.patterns]

    if not root_dir.is_dir():
        raise SystemExit(f"ERROR: Directory not found: {root_dir}")

    print("Multi-Threaded File Scanner (Chapter 2)")
    print(f"Directory: {root_dir}")
    print(f"Consumer threads: {args.workers} | Patterns: {', '.join(patterns)}")

    results, discovered, elapsed = run_scan(root_dir, args.workers, patterns)

    print(f"\nScan complete in {elapsed * 1000:.2f} ms")
    print(f"Files discovered: {discovered} | Files scanned: {results.files_scanned} | Total lines: {results.total_lines}")
    print(f"Total matches: {len(results.matches)} | Errors: {len(results.errors)}")

    print("\nMatches by Pattern:")
    for pattern in patterns:
        print(f"  {pattern:<10} : {results.pattern_counts.get(pattern, 0)}")

    print("\nFiles Scanned per Worker Thread:")
    for worker_name in sorted(results.thread_file_counts):
        print(f"  {worker_name:<16} : {results.thread_file_counts[worker_name]} file(s)")

    if args.verbose:
        print("\nMatched Lines:")
        for match in sorted(results.matches, key=lambda m: (m["file"], m["line"], m["pattern"])):
            print(f"  [{match['pattern']}] {match['file']}:{match['line']} ({match['worker']}) -> {match['text']}")

    report_payload = {
        "directory": str(root_dir),
        "workers": args.workers,
        "patterns": patterns,
        "elapsed_ms": round(elapsed * 1000, 2),
        "files_discovered": discovered,
        "files_scanned": results.files_scanned,
        "total_lines": results.total_lines,
        "pattern_counts": dict(results.pattern_counts),
        "thread_file_counts": dict(results.thread_file_counts),
        "matches": sorted(results.matches, key=lambda m: (m["file"], m["line"], m["pattern"])),
        "errors": results.errors,
    }
    args.report.write_text(json.dumps(report_payload, indent=2), encoding="utf-8")
    print(f"\nJSON report written to: {args.report}")


if __name__ == "__main__":
    main()
