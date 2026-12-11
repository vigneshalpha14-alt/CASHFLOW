"""LIFO Stack implementation for CashFlow reversible / undo operations."""

from __future__ import annotations
from typing import Any, Callable, Optional


class StackNode:
    """Node in a manual linked stack."""

    def __init__(self, data: dict[str, Any]) -> None:
        self.data: dict[str, Any] = data
        self.next: Optional[StackNode] = None


class UndoOperationStack:
    """Manual LIFO Stack tracking eligible reversible operations.

    Financial reversals create compensating transactions rather than deleting
    historical ledger entries.

    Time Complexities:
        - push: O(1)
        - pop: O(1)
        - peek: O(1)
        - display: O(n)
    """

    COMPLEXITIES = {
        "push": "O(1)",
        "pop": "O(1)",
        "peek": "O(1)",
        "display": "O(n)",
        "space": "O(n)",
    }

    def __init__(self, max_capacity: int = 50) -> None:
        self.top: Optional[StackNode] = None
        self._size: int = 0
        self.max_capacity: int = max_capacity

    def __len__(self) -> int:
        return self._size

    def is_empty(self) -> bool:
        return self.top is None

    def push(self, operation: dict[str, Any]) -> dict[str, Any]:
        """Push a reversible operation onto the top of the stack in O(1)."""
        if self._size >= self.max_capacity:
            return {
                "pushed": False,
                "reason": f"Stack overflow: maximum capacity ({self.max_capacity}) reached",
                "steps": ["Checked size >= max_capacity -> Stack Overflow"],
            }

        node = StackNode(operation)
        node.next = self.top
        self.top = node
        self._size += 1
        return {
            "pushed": True,
            "operation": operation,
            "size": self._size,
            "steps": [
                f"Created StackNode({operation.get('tx_ref', operation.get('label', 'OP'))})",
                "Set node.next = current top",
                f"Updated top pointer; stack height = {self._size}",
            ],
        }

    def pop(self) -> dict[str, Any]:
        """Pop the latest operation from the top of the stack in O(1)."""
        if self.top is None:
            return {
                "popped": False,
                "data": None,
                "reason": "Stack underflow: no operations to undo",
                "steps": ["Checked top pointer -> NULL (Stack Underflow)"],
            }

        removed = self.top
        self.top = self.top.next
        self._size -= 1
        return {
            "popped": True,
            "data": removed.data,
            "size": self._size,
            "steps": [
                f"Popped top node {removed.data.get('tx_ref', removed.data.get('label', 'OP'))}",
                "Moved top pointer to top.next",
                f"Stack height is now {self._size}",
            ],
        }

    def pop_eligible(
        self, eligibility_fn: Optional[Callable[[dict[str, Any]], tuple[bool, str]]] = None
    ) -> dict[str, Any]:
        """Pop the latest operation only if it passes eligibility checks."""
        if self.top is None:
            return {
                "popped": False,
                "data": None,
                "reason": "No eligible operations available on undo stack",
                "steps": ["Stack is empty"],
            }

        if eligibility_fn is not None:
            ok, reason = eligibility_fn(self.top.data)
            if not ok:
                return {
                    "popped": False,
                    "data": self.top.data,
                    "reason": reason,
                    "steps": [f"Top operation failed eligibility check: {reason}"],
                }

        return self.pop()

    def peek(self) -> Optional[dict[str, Any]]:
        """Inspect the top element without popping it."""
        return self.top.data if self.top else None

    def display(self) -> dict[str, Any]:
        """Return stack frames ordered from top (index 0) to bottom."""
        frames: list[dict[str, Any]] = []
        curr = self.top
        depth = 0
        while curr is not None:
            frames.append(
                {
                    "depth": depth,
                    "is_top": depth == 0,
                    "data": curr.data,
                }
            )
            curr = curr.next
            depth += 1
        return {
            "structure": "LIFO Undo Stack",
            "size": self._size,
            "max_capacity": self.max_capacity,
            "top": self.top.data.get("tx_ref") if self.top else "NULL",
            "frames": frames,
            "complexities": self.COMPLEXITIES,
        }

    def clear(self) -> None:
        self.top = None
        self._size = 0
