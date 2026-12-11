"""FIFO Queue implementation for CashFlow pending transactions."""

from __future__ import annotations
from typing import Any, Optional


class QueueNode:
    """Linked node used internally by PendingTransactionQueue."""

    def __init__(self, data: dict[str, Any]) -> None:
        self.data: dict[str, Any] = data
        self.next: Optional[QueueNode] = None


class PendingTransactionQueue:
    """Manual FIFO Queue using front and rear node pointers.

    Time Complexities:
        - enqueue: O(1)
        - dequeue: O(1)
        - peek: O(1)
        - display: O(n)
    """

    COMPLEXITIES = {
        "enqueue": "O(1)",
        "dequeue": "O(1)",
        "peek": "O(1)",
        "display": "O(n)",
        "space": "O(n)",
    }

    def __init__(self) -> None:
        self.front: Optional[QueueNode] = None
        self.rear: Optional[QueueNode] = None
        self._size: int = 0

    def __len__(self) -> int:
        return self._size

    def is_empty(self) -> bool:
        return self.front is None

    def enqueue(self, item: dict[str, Any]) -> dict[str, Any]:
        """Insert a pending transaction at the rear of the FIFO queue in O(1)."""
        node = QueueNode(item)
        if self.rear is None:
            self.front = self.rear = node
        else:
            self.rear.next = node
            self.rear = node
        self._size += 1
        return {
            "operation": "enqueue",
            "tx_ref": item.get("tx_ref"),
            "size": self._size,
            "steps": [
                f"Created QueueNode({item.get('tx_ref', 'PENDING')})",
                "Appended node at rear pointer (FIFO)",
                f"Queue length updated to {self._size}",
            ],
        }

    def dequeue(self) -> dict[str, Any]:
        """Remove and return the front transaction in O(1) FIFO order."""
        if self.front is None:
            return {
                "dequeued": False,
                "data": None,
                "reason": "Queue is empty (underflow)",
                "steps": ["Checked front pointer -> NULL (Queue Underflow)"],
            }

        removed = self.front
        self.front = self.front.next
        if self.front is None:
            self.rear = None
        self._size -= 1
        return {
            "dequeued": True,
            "data": removed.data,
            "size": self._size,
            "steps": [
                f"Selected front node {removed.data.get('tx_ref', 'PENDING')}",
                "Advanced front pointer to front.next",
                f"Remaining queue size: {self._size}",
            ],
        }

    def peek(self) -> Optional[dict[str, Any]]:
        """Inspect the front element without removing it."""
        return self.front.data if self.front else None

    def process_all(self) -> list[dict[str, Any]]:
        """Dequeue and return all transactions strictly in FIFO order."""
        processed: list[dict[str, Any]] = []
        while not self.is_empty():
            res = self.dequeue()
            if res["dequeued"] and res["data"] is not None:
                processed.append(res["data"])
        return processed

    def display(self) -> dict[str, Any]:
        """Return queue items from front to rear for visualization."""
        items: list[dict[str, Any]] = []
        curr = self.front
        pos = 0
        while curr is not None:
            items.append(
                {
                    "position": pos,
                    "is_front": pos == 0,
                    "is_rear": curr.next is None,
                    "data": curr.data,
                }
            )
            curr = curr.next
            pos += 1
        return {
            "structure": "FIFO Queue",
            "size": self._size,
            "front": self.front.data.get("tx_ref") if self.front else "NULL",
            "rear": self.rear.data.get("tx_ref") if self.rear else "NULL",
            "items": items,
            "complexities": self.COMPLEXITIES,
        }

    def clear(self) -> None:
        self.front = None
        self.rear = None
        self._size = 0
