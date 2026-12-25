"""Lightweight MPI-style message-passing communicator over multiprocessing.Queue.

Mirrors the core collective operations from Packt's Chapter 4 MPI examples
(broadcast.py, scatter.py, gather.py, pointToPointCommunication.py) using only
the Python standard library so it runs natively on Windows 11 without MS-MPI.
"""

from __future__ import annotations

import multiprocessing
from typing import Any


class ProcessComm:
    """Point-to-point and collective message passing for a group of processes."""

    def __init__(
        self,
        rank: int,
        size: int,
        mailboxes: list[multiprocessing.Queue],
    ) -> None:
        self.rank = rank
        self.size = size
        self._mailboxes = mailboxes

    def send(self, data: Any, dest: int, tag: str = "msg") -> None:
        """Send a Python object to a destination rank (mirrors comm.send)."""
        self._mailboxes[dest].put((self.rank, tag, data))

    def recv(self, source: int | None = None, tag: str | None = None) -> Any:
        """Receive a matching message from the local rank mailbox (mirrors comm.recv)."""
        deferred: list[tuple[int, str, Any]] = []
        mailbox = self._mailboxes[self.rank]
        try:
            while True:
                msg_src, msg_tag, payload = mailbox.get()
                src_ok = source is None or msg_src == source
                tag_ok = tag is None or msg_tag == tag
                if src_ok and tag_ok:
                    return payload
                deferred.append((msg_src, msg_tag, payload))
        finally:
            for item in deferred:
                mailbox.put(item)

    def bcast(self, data: Any, root: int = 0) -> Any:
        """Broadcast a value from root to all ranks (mirrors comm.bcast)."""
        if self.rank == root:
            for target in range(self.size):
                if target != root:
                    self.send(data, dest=target, tag="bcast")
            return data
        return self.recv(source=root, tag="bcast")

    def scatter(self, items: list[Any] | None, root: int = 0) -> Any:
        """Scatter a list of size elements from root to each rank (mirrors comm.scatter)."""
        if self.rank == root:
            if items is None or len(items) != self.size:
                raise ValueError(f"scatter requires exactly {self.size} chunks on root rank {root}.")
            for target in range(self.size):
                if target != root:
                    self.send(items[target], dest=target, tag="scatter")
            return items[root]
        return self.recv(source=root, tag="scatter")

    def gather(self, data: Any, root: int = 0) -> list[Any] | None:
        """Gather one item from every rank onto root ordered by rank (mirrors comm.gather)."""
        if self.rank == root:
            collected: list[Any] = [None] * self.size
            collected[root] = data
            for src in range(self.size):
                if src != root:
                    collected[src] = self.recv(source=src, tag="gather")
            return collected
        self.send(data, dest=root, tag="gather")
        return None


def create_communicator_mailboxes(size: int) -> list[multiprocessing.Queue]:
    """Allocate one mailbox Queue per rank."""
    return [multiprocessing.Queue() for _ in range(size)]
