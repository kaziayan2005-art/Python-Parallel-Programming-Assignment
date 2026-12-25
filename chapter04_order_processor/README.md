# Chapter 4 — Message-Passing Order Processing System

## Original Concept
In the Packt repository (`Chapter04/`), all examples use **MPI (`mpi4py`)** for distributed-memory message passing:
- `broadcast.py` — root broadcasts shared state (`comm.bcast`).
- `scatter.py` — root splits and distributes an array across ranks (`comm.scatter`).
- `gather.py` — root collects results back from every rank (`comm.gather`).
- `pointToPointCommunication.py` — explicit `comm.send` / `comm.recv` between ranks.

> **Important — MPI-Inspired, Not Native MPI:** `ProcessComm` in [`comm.py`](comm.py) is a **Python standard-library, MPI-inspired implementation** built on `multiprocessing.Queue` mailboxes — it is **not native MPI** (`mpi4py` / MS-MPI). Running native `mpi4py` on Windows 11 requires installing the Microsoft MPI runtime (`msmpisetup.exe`), SDK (`msmpisdk.msi`), updating `PATH`, and installing the third-party `mpi4py` package.
>
> **Scope & limitations vs. native MPI:**
> - Runs on a **single machine** using spawned `multiprocessing.Process` ranks (not `mpiexec` across a cluster).
> - Uses Python `pickle` over OS pipes rather than native `msmpi.dll` zero-copy typed buffers.
> - Implements a core subset (`send`, `recv`, `bcast`, `scatter`, `gather`); does **not** include `Reduce`, `Alltoall`, `Barrier`, `Create_cart`, or non-blocking `isend`/`irecv`.
> - Uses a linear dequeue/re-queue loop for `recv(source, tag)` rather than strict MPI message-envelope ordering.

| `mpi4py` Method | `ProcessComm` Equivalent | Role in Order Processor |
|---|---|---|
| `comm.bcast(data, root=0)` | `comm.bcast(config, root=0)` | Broadcast pricing, tax, discount, and review rules |
| `comm.scatter(chunks, root=0)` | `comm.scatter(chunks, root=0)` | Distribute e-commerce order chunks to all ranks |
| `comm.gather(result, root=0)` | `comm.gather(batch, root=0)` | Collect processed batches back onto Rank 0 |
| `comm.send` / `comm.recv` | `comm.send` / `comm.recv` | Underlying point-to-point rank mailbox messaging |

## Modifications & Features
- Loads 16 realistic orders from [`sample_orders.csv`](sample_orders.csv) across 4 regions (`PK`, `US`, `EU`, `APAC`) and 4 customer tiers (`standard`, `silver`, `gold`, `vip`).
- Every rank runs in its own OS process (SPMD model) and calculates subtotal, tiered discount, regional tax, shipping fee, priority (`EXPRESS`, `STANDARD`, `REVIEW`), and fraud/bulk review flags.
- Rank 0 aggregates financials, priority counts, regional revenue, and flagged orders, then writes `processed_orders_report.json` (git-ignored runtime output).
- Supports arbitrary `--ranks` (≥ 2), automatically balancing uneven order counts across ranks.

## Files
- [`comm.py`](comm.py) — Stdlib MPI-style `ProcessComm` message-passing layer.
- [`order_processor.py`](order_processor.py) — SPMD order processing application and CLI.
- [`sample_orders.csv`](sample_orders.csv) — Sample e-commerce orders dataset.

## How to Run
```powershell
python chapter04_order_processor\order_processor.py
```

Custom rank count:
```powershell
python chapter04_order_processor\order_processor.py --ranks 3
```

## Sample Output (Executed on Windows 11, Python 3.11.9)
```text
Message-Passing Order Processing System (Chapter 4)
Input: sample_orders.csv | Ranks: 4 (bcast -> scatter -> compute -> gather)

Rank Execution Breakdown:
  Rank 0 (PID 15908 ) : processed 4 order(s)
  Rank 1 (PID 13032 ) : processed 4 order(s)
  Rank 2 (PID 20284 ) : processed 4 order(s)
  Rank 3 (PID 11320 ) : processed 4 order(s)

Order Financial Summary:
  Total Orders     : 16
  Gross Subtotal   : $10,615.48
  Total Discounts  : -$628.50
  Total Tax        : $933.03
  Total Shipping   : $165.00
  Net Revenue      : $11,085.01

Priority Breakdown:
  EXPRESS    : 7
  STANDARD   : 6
  REVIEW     : 3

Revenue by Region:
  APAC   : $888.51
  EU     : $660.72
  PK     : $807.61
  US     : $8,728.17

Flagged for Review: ORD-1006, ORD-1009, ORD-1014
```
