# Chapter 6 — Mini Distributed Task Processor

## Original Concept
In the Packt repository (`Chapter06/`), distributed computing is demonstrated with three approaches:
- `socket/` (`server.py`, `client.py`, `server2.py`, `client2.py`) — raw TCP client-server communication using Python's `socket` module.
- `Pyro4/` — remote method calls (requires third-party `Pyro4`).
- `Celery/` — distributed task queues (requires `celery` and a RabbitMQ/Redis broker).

This project builds on the **TCP socket** approach from `Chapter06/socket/` so it requires zero external brokers, cloud services, or third-party packages and runs cleanly on Windows 11.

## Modifications & Features
- **Length-safe JSON framing ([`protocol.py`](protocol.py))**: Newline-delimited UTF-8 JSON helper (`send_json`, `recv_json`, `rpc_call`) over TCP sockets.
- **Standalone TCP worker nodes ([`worker.py`](worker.py))**: Execute four practical task types:
  - `word_count` — total words, unique words, and top keyword frequency.
  - `matrix_stats` — count, min, max, mean, and sum over numeric matrices.
  - `hash_batch` — iterated SHA-256 checksum computation.
  - `prime_count` — prime counting across integer ranges.
- **Concurrent TCP coordinator ([`coordinator.py`](coordinator.py))**: Accepts task batches from clients, dispatches tasks concurrently across registered workers via `ThreadPoolExecutor` with **round-robin load balancing** and **automatic failover** to healthy workers if a node is unreachable.
- **Graceful lifecycle control**: Supports `PING` readiness probes and `SHUTDOWN` propagation from coordinator to workers.
- **One-command Windows demo ([`run_demo.py`](run_demo.py))**: Launches 3 independent worker processes + 1 coordinator process, submits a 12-task batch, prints execution metrics, saves `task_results.json` (git-ignored), and shuts every process down cleanly.

## Files
- [`protocol.py`](protocol.py) — Shared JSON-over-TCP protocol helpers.
- [`worker.py`](worker.py) — Independent TCP task worker server.
- [`coordinator.py`](coordinator.py) — Round-robin TCP coordinator with failover.
- [`client.py`](client.py) — Client submitting a 12-task sample batch.
- [`run_demo.py`](run_demo.py) — Self-contained multi-process launcher and teardown script.

## How to Run

### Option 1: Single-command automated demo (recommended)
```powershell
python chapter06_distributed_processor\run_demo.py
```

### Option 2: Separate terminals (manual distributed mode)
```powershell
# Terminal 1-3: start worker nodes
python chapter06_distributed_processor\worker.py --port 5011 --worker-id worker-1
python chapter06_distributed_processor\worker.py --port 5012 --worker-id worker-2
python chapter06_distributed_processor\worker.py --port 5013 --worker-id worker-3

# Terminal 4: start coordinator
python chapter06_distributed_processor\coordinator.py --port 5000 --workers 127.0.0.1:5011,127.0.0.1:5012,127.0.0.1:5013

# Terminal 5: run client
python chapter06_distributed_processor\client.py --port 5000
```

## Scope & Limitations
- **Tested on `localhost` only:** All multi-worker TCP execution, round-robin dispatch, and failover tests were run across separate OS processes on `127.0.0.1` loopback — **not** across multiple physical machines on a LAN or WAN.
- To run across separate machines, bind workers and coordinator to routable LAN IPs (`--host 0.0.0.0`) and allow the chosen TCP ports through each host's firewall (there is no TLS/authentication layer in this educational demo).

## Sample Output (Executed on Windows 11, Python 3.11.9)
```text
Mini Distributed Task Processor (Chapter 6)
Starting 3 TCP worker nodes and 1 TCP coordinator on 127.0.0.1...

Coordinator PID: 6660 | Tasks OK: 12/12 | Batch time: 363.85 ms

Task   Type           Worker         PID   Port  Time (ms)  Result
------------------------------------------------------------------------------------------
T01    word_count     worker-1     19704   5051       0.11  {"total_words": 10, "unique_words": 9, "top_word": "distributed", "top_freq": 2}
T02    matrix_stats   worker-2     19244   5052       0.44  {"count": 6, "min": 87.4, "max": 210.0, "mean": 132.65, "sum": 795.9}
T03    hash_batch     worker-3     20328   5053     111.27  {"iterations": 60000, "digest_prefix": "259799581674"}
T04    prime_count    worker-1     19704   5051      81.80  {"start": 100000, "end": 160000, "primes": 5091}
T05    word_count     worker-2     19244   5052       0.12  {"total_words": 11, "unique_words": 11, "top_word": "tcp", "top_freq": 1}
T06    matrix_stats   worker-3     20328   5053       0.10  {"count": 9, "min": 42.0, "max": 88.0, "mean": 61.56, "sum": 554.0}
T07    hash_batch     worker-1     19704   5051     131.08  {"iterations": 60000, "digest_prefix": "a8442eac1949"}
T08    prime_count    worker-2     19244   5052     111.74  {"start": 160001, "end": 220000, "primes": 4935}
T09    word_count     worker-3     20328   5053       0.11  {"total_words": 11, "unique_words": 11, "top_word": "worker", "top_freq": 1}
T10    matrix_stats   worker-1     19704   5051       0.15  {"count": 6, "min": 289.9, "max": 402.0, "mean": 336.45, "sum": 2018.7}
T11    hash_batch     worker-2     19244   5052     117.34  {"iterations": 60000, "digest_prefix": "e0578464875d"}
T12    prime_count    worker-3     20328   5053     100.16  {"start": 220001, "end": 280000, "primes": 4814}

Load Distribution Across Worker Nodes:
  worker-1   : 4 task(s)
  worker-2   : 4 task(s)
  worker-3   : 4 task(s)
```
