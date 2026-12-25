# Chapter 2 — Multi-Threaded File Scanner

## Original Concept
In the Packt repository (`Chapter02/`):
- `Threading_with_queue.py` — demonstrates thread synchronization using the **Producer–Consumer** pattern with `threading.Thread` and `queue.Queue`.
- `MyThreadClass_lock.py` — demonstrates protecting shared critical sections with `threading.Lock`.

> **Issue fixed from the original repo:** In `Threading_with_queue.py`, the `Consumer` threads loop forever (`while True:`) and never receive a termination signal, so `join()` hangs indefinitely. This implementation uses **poison-pill sentinels** (`None`)—one per worker thread—for graceful shutdown.

## Modifications & Features
- **Producer thread (`FileProducer`)**: Walks a directory tree and pushes text files (`.log`, `.py`, `.ini`, `.cfg`, `.csv`, `.md`, `.txt`, `.json`) onto a bounded `queue.Queue(maxsize=32)`.
- **Consumer worker threads (`FileScannerWorker`)**: Pull file paths concurrently, scan each line for configurable case-insensitive patterns (default: `ERROR`, `WARNING`, `CRITICAL`, `TODO`), and call `queue.task_done()` reliably inside a `finally` block.
- **Lock-protected aggregation (`ScanResults`)**: Merges counts, lines read, per-thread workload stats, and match records under a `threading.Lock` so no updates are lost across concurrent threads.
- **Reporting**: Prints console summary plus per-worker file counts and writes a structured `scan_report.json` (git-ignored runtime output).
- **Sample dataset**: Includes 8 realistic files in [`sample_files/`](sample_files/) covering service logs, Python modules, config files, CSV tickets, and release notes.

## Files
- [`scanner.py`](scanner.py) — Producer-consumer multi-threaded file scanner CLI.
- [`sample_files/`](sample_files/) — Sample logs, source files, configs, CSV data, and docs.

## How to Run
```powershell
python chapter02_file_scanner\scanner.py
```

Show every matched line:
```powershell
python chapter02_file_scanner\scanner.py --verbose
```

Custom directory, worker count, and patterns:
```powershell
python chapter02_file_scanner\scanner.py --path chapter02_file_scanner\sample_files --workers 4 --patterns TODO CRITICAL
```

## Sample Output (Executed on Windows 11, Python 3.11.9)
```text
Multi-Threaded File Scanner (Chapter 2)
Directory: C:\Users\kazi ayan\Desktop\pdcass\chapter02_file_scanner\sample_files
Consumer threads: 4 | Patterns: ERROR, WARNING, CRITICAL, TODO

Scan complete in 4.74 ms
Files discovered: 8 | Files scanned: 8 | Total lines: 53
Total matches: 23 | Errors: 0

Matches by Pattern:
  ERROR      : 7
  WARNING    : 7
  CRITICAL   : 5
  TODO       : 4

Files Scanned per Worker Thread:
  ScannerWorker-1  : 2 file(s)
  ScannerWorker-2  : 1 file(s)
  ScannerWorker-3  : 2 file(s)
  ScannerWorker-4  : 3 file(s)
```
