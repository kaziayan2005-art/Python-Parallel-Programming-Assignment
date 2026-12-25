"""Chapter 4: Message-Passing Order Processing System.

Reimplements Packt's Chapter 4 MPI collective communication pattern
(broadcast.py, scatter.py, gather.py) as an e-commerce order processor.
Uses a pure-stdlib ProcessComm built on multiprocessing.Queue so it runs
natively on Windows 11 with zero external dependencies (no MS-MPI required).
"""

from __future__ import annotations

import argparse
import csv
import json
import multiprocessing
import os
from collections import Counter
from pathlib import Path
from typing import Any

from comm import ProcessComm, create_communicator_mailboxes


DEFAULT_CONFIG = {
    "tier_discounts": {
        "standard": 0.00,
        "silver": 0.05,
        "gold": 0.10,
        "vip": 0.15,
    },
    "tax_rates": {
        "PK": 0.17,
        "US": 0.08,
        "EU": 0.20,
        "APAC": 0.10,
    },
    "free_shipping_threshold": 250.00,
    "flat_shipping_fee": 15.00,
    "review_threshold": 2500.00,
}


def load_orders(csv_path: Path) -> list[dict[str, Any]]:
    orders: list[dict[str, Any]] = []
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            orders.append(
                {
                    "order_id": row["order_id"],
                    "customer": row["customer"],
                    "tier": row["tier"].strip().lower(),
                    "region": row["region"].strip().upper(),
                    "item": row["item"],
                    "quantity": int(row["quantity"]),
                    "unit_price": float(row["unit_price"]),
                }
            )
    return orders


def split_evenly(items: list[dict[str, Any]], parts: int) -> list[list[dict[str, Any]]]:
    base, extra = divmod(len(items), parts)
    chunks: list[list[dict[str, Any]]] = []
    cursor = 0
    for idx in range(parts):
        size = base + (1 if idx < extra else 0)
        chunks.append(items[cursor : cursor + size])
        cursor += size
    return chunks


def process_order(order: dict[str, Any], config: dict[str, Any], rank: int, pid: int) -> dict[str, Any]:
    subtotal = round(order["quantity"] * order["unit_price"], 2)
    discount_rate = config["tier_discounts"].get(order["tier"], 0.0)
    discount = round(subtotal * discount_rate, 2)
    taxable_amount = subtotal - discount
    tax_rate = config["tax_rates"].get(order["region"], 0.10)
    tax = round(taxable_amount * tax_rate, 2)
    shipping = (
        0.0
        if taxable_amount >= config["free_shipping_threshold"]
        else config["flat_shipping_fee"]
    )
    total = round(taxable_amount + tax + shipping, 2)

    flags: list[str] = []
    if total >= config["review_threshold"]:
        flags.append("HIGH_VALUE_REVIEW")
    if order["quantity"] >= 5 and order["tier"] == "standard":
        flags.append("BULK_STANDARD_CHECK")

    if flags:
        priority = "REVIEW"
    elif order["tier"] in ("vip", "gold"):
        priority = "EXPRESS"
    else:
        priority = "STANDARD"

    return {
        "order_id": order["order_id"],
        "customer": order["customer"],
        "region": order["region"],
        "tier": order["tier"],
        "subtotal": subtotal,
        "discount": discount,
        "tax": tax,
        "shipping": shipping,
        "total": total,
        "priority": priority,
        "flags": flags,
        "processed_by_rank": rank,
        "processed_by_pid": pid,
    }


def rank_worker(
    rank: int,
    size: int,
    mailboxes: list[multiprocessing.Queue],
    orders_path_str: str,
    report_path_str: str,
    result_queue: multiprocessing.Queue,
) -> None:
    """Entry point for every rank (mirrors an MPI SPMD program)."""
    comm = ProcessComm(rank, size, mailboxes)
    pid = os.getpid()

    # 1. Rank 0 loads orders & pricing rules, then broadcasts config to all ranks.
    if rank == 0:
        all_orders = load_orders(Path(orders_path_str))
        chunks = split_evenly(all_orders, size)
        config = DEFAULT_CONFIG
    else:
        chunks = None
        config = None

    config = comm.bcast(config, root=0)

    # 2. Scatter order chunks from Rank 0 across all ranks.
    my_chunk: list[dict[str, Any]] = comm.scatter(chunks, root=0)

    # 3. Each rank independently processes its assigned orders.
    my_processed = [process_order(order, config, rank, pid) for order in my_chunk]

    # 4. Gather processed batches back to Rank 0.
    gathered = comm.gather(
        {"rank": rank, "pid": pid, "orders": my_processed},
        root=0,
    )

    if rank == 0 and gathered is not None:
        all_processed = [
            order
            for rank_batch in gathered
            for order in rank_batch["orders"]
        ]
        summary = build_summary(gathered, all_processed)
        report = {"summary": summary, "orders": all_processed}
        Path(report_path_str).write_text(json.dumps(report, indent=2), encoding="utf-8")
        result_queue.put(summary)


def build_summary(
    gathered: list[dict[str, Any]],
    all_processed: list[dict[str, Any]],
) -> dict[str, Any]:
    priority_counts = Counter(o["priority"] for o in all_processed)
    region_revenue: dict[str, float] = {}
    for order in all_processed:
        region = order["region"]
        region_revenue[region] = round(region_revenue.get(region, 0.0) + order["total"], 2)

    return {
        "total_orders": len(all_processed),
        "gross_subtotal": round(sum(o["subtotal"] for o in all_processed), 2),
        "total_discounts": round(sum(o["discount"] for o in all_processed), 2),
        "total_tax": round(sum(o["tax"] for o in all_processed), 2),
        "total_shipping": round(sum(o["shipping"] for o in all_processed), 2),
        "net_revenue": round(sum(o["total"] for o in all_processed), 2),
        "priority_counts": dict(priority_counts),
        "region_revenue": region_revenue,
        "flagged_orders": [o["order_id"] for o in all_processed if o["flags"]],
        "rank_stats": [
            {
                "rank": batch["rank"],
                "pid": batch["pid"],
                "orders_processed": len(batch["orders"]),
            }
            for batch in gathered
        ],
    }


def parse_args() -> argparse.Namespace:
    base_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(
        description="Process e-commerce orders via MPI-style broadcast/scatter/gather."
    )
    parser.add_argument("--orders", type=Path, default=base_dir / "sample_orders.csv", help="Input CSV path")
    parser.add_argument("--ranks", type=int, default=4, help="Number of worker processes/ranks")
    parser.add_argument(
        "--report",
        type=Path,
        default=base_dir / "processed_orders_report.json",
        help="Output JSON report path",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.ranks < 2:
        raise SystemExit("ERROR: --ranks must be at least 2 to demonstrate message passing.")
    if not args.orders.is_file():
        raise SystemExit(f"ERROR: Orders file not found: {args.orders}")

    mailboxes = create_communicator_mailboxes(args.ranks)
    result_queue: multiprocessing.Queue = multiprocessing.Queue()

    processes = [
        multiprocessing.Process(
            target=rank_worker,
            args=(rank, args.ranks, mailboxes, str(args.orders.resolve()), str(args.report.resolve()), result_queue),
            name=f"MPI-Rank-{rank}",
        )
        for rank in range(args.ranks)
    ]

    print("Message-Passing Order Processing System (Chapter 4)")
    print(f"Input: {args.orders.name} | Ranks: {args.ranks} (bcast -> scatter -> compute -> gather)")

    for proc in processes:
        proc.start()

    summary = result_queue.get()
    for proc in processes:
        proc.join()

    print("\nRank Execution Breakdown:")
    for stat in summary["rank_stats"]:
        print(f"  Rank {stat['rank']} (PID {stat['pid']:<6}) : processed {stat['orders_processed']} order(s)")

    print("\nOrder Financial Summary:")
    print(f"  Total Orders     : {summary['total_orders']}")
    print(f"  Gross Subtotal   : ${summary['gross_subtotal']:,.2f}")
    print(f"  Total Discounts  : -${summary['total_discounts']:,.2f}")
    print(f"  Total Tax        : ${summary['total_tax']:,.2f}")
    print(f"  Total Shipping   : ${summary['total_shipping']:,.2f}")
    print(f"  Net Revenue      : ${summary['net_revenue']:,.2f}")

    print("\nPriority Breakdown:")
    for level in ("EXPRESS", "STANDARD", "REVIEW"):
        print(f"  {level:<10} : {summary['priority_counts'].get(level, 0)}")

    print("\nRevenue by Region:")
    for region, rev in sorted(summary["region_revenue"].items()):
        print(f"  {region:<6} : ${rev:,.2f}")

    print(f"\nFlagged for Review: {', '.join(summary['flagged_orders']) or 'None'}")
    print(f"JSON report written to: {args.report.resolve()}")


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
