"""Workload definitions for the Parallel Task Performance Comparer.

Provides both:
- A CPU-bound workload (iterated SHA-256 checksum computation over invoice payloads)
  where Python's GIL limits multithreading speedup.
- An I/O-bound workload (simulated network/API latency plus payload parsing)
  where both multithreading and multiprocessing overlap wait times.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from typing import Any


SAMPLE_INVOICE_PAYLOAD = json.dumps(
    {
        "merchant": "Northwind Traders",
        "currency": "USD",
        "items": [
            {"sku": "LAP-101", "qty": 1, "unit_price": 899.50},
            {"sku": "MSE-204", "qty": 2, "unit_price": 24.99},
            {"sku": "HUB-309", "qty": 1, "unit_price": 45.00},
        ],
    }
)


def process_cpu_batch(batch_id: int, iterations: int) -> dict[str, Any]:
    """Compute chained SHA-256 digests to simulate CPU-heavy signature verification."""
    digest = f"invoice-batch-{batch_id}-seed".encode("utf-8")
    for idx in range(iterations):
        digest = hashlib.sha256(digest + f":{idx}".encode("ascii")).digest()

    return {
        "batch_id": batch_id,
        "pid": os.getpid(),
        "tid": threading.get_ident(),
        "result": digest.hex()[:12],
    }


def process_io_batch(batch_id: int, delay_sec: float) -> dict[str, Any]:
    """Simulate an external HTTP/database fetch followed by JSON total calculation."""
    time.sleep(delay_sec)
    payload = json.loads(SAMPLE_INVOICE_PAYLOAD)
    total = round(
        sum(item["qty"] * item["unit_price"] for item in payload["items"])
        + (batch_id * 0.5),
        2,
    )
    return {
        "batch_id": batch_id,
        "pid": os.getpid(),
        "tid": threading.get_ident(),
        "result": f"{total:.2f}",
    }
