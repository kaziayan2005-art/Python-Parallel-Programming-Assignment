# Python Parallel Programming Cookbook — Assignment

Practical reimplementations of selected examples from Chapters 1, 2, 3, 4, 6, and 7 of Packt's
[Python Parallel Programming Cookbook (Second Edition)](https://github.com/PacktPublishing/Python-Parallel-Programming-Cookbook-Second-Edition).

Every chapter project uses **Python 3.11 standard library modules only** (no third-party packages, paid APIs, cloud services, or GPU requirements), is Windows 11 safe (`if __name__ == "__main__":` + `freeze_support()`), and stays lightweight for an Intel i7-8665U / 8 GB RAM laptop.

## Assignment Overview

| Chapter | Folder | Original Packt Concept | Customized Mini Application | Core Verification |
|---|---|---|---|---|
| **1** | [`chapter01_performance_comparer/`](chapter01_performance_comparer/) | `serial_test.py`, `multithreading_test.py`, `multiprocessing_test.py` | **Parallel Task Performance Comparer** (CPU-bound SHA-256 + I/O-bound latency) | CPU: MP `2.08x` vs Threads `1.05x`; I/O: Threads `4.00x` vs MP `2.38x` (`PASS`) |
| **2** | [`chapter02_file_scanner/`](chapter02_file_scanner/) | `Threading_with_queue.py` + `MyThreadClass_lock.py` | **Multi-Threaded File Scanner** (Producer–Consumer queue + `Lock` + poison-pill shutdown) | 8 files, 53 lines, 23 matches across 4 worker threads (`4.74 ms`) |
| **3** | [`chapter03_prime_analyzer/`](chapter03_prime_analyzer/) | `process_pool.py` (`multiprocessing.Pool.map`) | **Parallel Prime Number Analyzer** (primes, twin primes, largest gap, digit distribution) | `1..1,200,000`: `1.957 s` → `1.008 s` (`1.94x`) across 4 PIDs (`PASS`) |
| **4** | [`chapter04_order_processor/`](chapter04_order_processor/) | MPI (`mpi4py`): `broadcast.py`, `scatter.py`, `gather.py` | **Message-Passing Order Processing System** (stdlib MPI-inspired `ProcessComm`, not native MPI) | 16 orders across 4 ranks/PIDs; exact totals & review flags (`$11,085.01`) |
| **6** | [`chapter06_distributed_processor/`](chapter06_distributed_processor/) | `socket/server.py` & `socket/client.py` | **Mini Distributed Task Processor** (TCP coordinator, 3 TCP workers, failover) | 12/12 tasks balanced `4/4/4` on `localhost` (`127.0.0.1`); failover tested |
| **7** | [`chapter07_docker_app/`](chapter07_docker_app/) | `how to containerize a Python application/` | **Containerized System Info & Health API** (`ThreadingHTTPServer` + `Dockerfile`) | 6/6 local HTTP checks passed; **Docker runtime verification pending** |

## Repository Structure

```text
.
├── .gitignore
├── README.md
├── chapter01_performance_comparer/
│   ├── README.md
│   ├── comparer.py
│   └── workload.py
├── chapter02_file_scanner/
│   ├── README.md
│   ├── scanner.py
│   └── sample_files/
├── chapter03_prime_analyzer/
│   ├── README.md
│   └── analyzer.py
├── chapter04_order_processor/
│   ├── README.md
│   ├── comm.py
│   ├── order_processor.py
│   └── sample_orders.csv
├── chapter06_distributed_processor/
│   ├── README.md
│   ├── client.py
│   ├── coordinator.py
│   ├── protocol.py
│   ├── run_demo.py
│   └── worker.py
└── chapter07_docker_app/
    ├── .dockerignore
    ├── Dockerfile
    ├── README.md
    ├── app.py
    ├── requirements.txt
    └── test_app.py
```

## Quick Start Commands (Windows 11 / Python 3.11)

```powershell
# Chapter 1 — Parallel Task Performance Comparer
python chapter01_performance_comparer\comparer.py

# Chapter 2 — Multi-Threaded File Scanner
python chapter02_file_scanner\scanner.py --verbose

# Chapter 3 — Parallel Prime Number Analyzer
python chapter03_prime_analyzer\analyzer.py

# Chapter 4 — Message-Passing Order Processing System
python chapter04_order_processor\order_processor.py

# Chapter 6 — Mini Distributed Task Processor (3 TCP workers + coordinator)
python chapter06_distributed_processor\run_demo.py

# Chapter 7 — Containerized System Info & Health API (local tests)
python chapter07_docker_app\test_app.py
```

## Tested Environment
- **OS:** Windows 11 (build 26300)
- **Python:** 3.11.9 (standard library only)
- **Hardware:** 8 logical CPUs (Intel Core i7-8665U, 8 GB RAM)
- **Docker:** Not installed in the test environment (WSL2 and Docker Desktop are absent) — **Docker runtime verification is pending** for Chapter 7 (`docker build`, `docker run`, `HEALTHCHECK`, and non-root container user). All HTTP routes were verified locally with `test_app.py`.

## Known Limitations
- **Chapter 4:** Uses a standard-library **MPI-inspired** `ProcessComm` implementation over `multiprocessing.Queue`, **not** native MPI (`mpi4py` / MS-MPI). It runs on a single machine and does not implement `Reduce`, `Alltoall`, Cartesian topologies, or strict MPI envelope ordering.
- **Chapter 6:** Distributed TCP execution and failover were tested on **`localhost` (`127.0.0.1`) only**, not across multiple physical machines on a network.
- **Chapter 7:** **Docker runtime verification is pending** because Docker Desktop and WSL2 are not installed on the test machine.

## Notable Technical Decisions
- **Chapter 1** fixes a bug in Packt's `multithreading_test.py` where `target=do_something(size, out_list)` executed synchronously on the main thread.
- **Chapter 2** fixes the infinite consumer loop in Packt's `Threading_with_queue.py` using poison-pill sentinels (`None`).
- **Chapter 4** provides a lightweight, standard-library **MPI-inspired** `ProcessComm` over `multiprocessing.Queue` (**not** native MPI / `mpi4py`) demonstrating `bcast`, `scatter`, and `gather` concepts without requiring MS-MPI on Windows.
- **Chapter 6** uses TCP sockets from `Chapter06/socket/` rather than Celery/Pyro4 to avoid external brokers or packages.
- **Chapter 7** upgrades `dockerize.py` from Flask + `python:alpine3.7` to stdlib `ThreadingHTTPServer` + `python:3.11-slim` with a non-root user and `HEALTHCHECK`.

## Preparing to Upload to GitHub
This repository is initialized locally with one commit per chapter and no remote configured or pushed. To publish it to your own GitHub repository:

```powershell
# Optional: set your own Git author identity before pushing
git config user.name "Your Name"
git config user.email "you@example.com"

# Add your GitHub remote and push when ready
git remote add origin https://github.com/<your-username>/<your-repo>.git
git branch -M main
git push -u origin main
```
