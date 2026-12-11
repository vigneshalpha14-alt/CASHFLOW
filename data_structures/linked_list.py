"""Singly Linked List implementation for CashFlow transaction history."""

from __future__ import annotations
from typing import Any, Callable, Optional


class ListNode:
    """Node in a singly linked list storing a single transaction record."""

    def __init__(self, data: dict[str, Any]) -> None:
        self.data: dict[str, Any] = data
        self.next: Optional[ListNode] = None


class TransactionLinkedList:
    """Manual singly linked list maintaining chronological transaction history.

    Time Complexities:
        - insert_at_head: O(1)
        - insert_at_tail: O(1) using tail pointer
        - delete: O(n)
        - search: O(n)
        - traverse / display: O(n)
    """

    COMPLEXITIES = {
        "insert_head": "O(1)",
        "insert_tail": "O(1)",
        "delete": "O(n)",
        "search": "O(n)",
        "traverse": "O(n)",
        "space": "O(n)",
    }

    def __init__(self) -> None:
        self.head: Optional[ListNode] = None
        self.tail: Optional[ListNode] = None
        self._size: int = 0

    def __len__(self) -> int:
        return self._size

    def is_empty(self) -> bool:
        return self.head is None

    def insert_at_head(self, data: dict[str, Any]) -> dict[str, Any]:
        """Insert a transaction node at the beginning of the list in O(1)."""
        node = ListNode(data)
        if self.head is None:
            self.head = self.tail = node
        else:
            node.next = self.head
            self.head = node
        self._size += 1
        return {
            "operation": "insert_at_head",
            "tx_ref": data.get("tx_ref"),
            "size": self._size,
            "steps": [
                f"Created ListNode({data.get('tx_ref', 'TX')})",
                "Set node.next = previous head",
                "Updated head pointer to new node",
            ],
        }

    def insert_at_tail(self, data: dict[str, Any]) -> dict[str, Any]:
        """Insert a transaction node at the end of the list in O(1)."""
        node = ListNode(data)
        if self.head is None:
            self.head = self.tail = node
        else:
            assert self.tail is not None
            self.tail.next = node
            self.tail = node
        self._size += 1
        return {
            "operation": "insert_at_tail",
            "tx_ref": data.get("tx_ref"),
            "size": self._size,
            "steps": [
                f"Created ListNode({data.get('tx_ref', 'TX')})",
                "Linked previous tail.next to new node",
                "Updated tail pointer to new node",
            ],
        }

    def insert(self, data: dict[str, Any], at_head: bool = True) -> dict[str, Any]:
        """Insert transaction (defaults to head for newest-first order)."""
        return self.insert_at_head(data) if at_head else self.insert_at_tail(data)

    def delete(
        self,
        key: str,
        key_field: str = "tx_ref",
        permit_fn: Optional[Callable[[dict[str, Any]], bool]] = None,
    ) -> dict[str, Any]:
        """Delete the first matching node if permitted.

        Returns a status dict with traversal steps and deleted payload if removed.
        """
        steps: list[str] = []
        prev: Optional[ListNode] = None
        curr = self.head
        index = 0

        while curr is not None:
            curr_val = str(curr.data.get(key_field, ""))
            steps.append(f"Index {index}: Checked node {curr_val}")
            if curr_val == str(key):
                if permit_fn is not None and not permit_fn(curr.data):
                    steps.append(f"Deletion denied by financial integrity policy for {curr_val}")
                    return {
                        "deleted": False,
                        "reason": "Deletion not permitted for committed financial record",
                        "steps": steps,
                    }

                if prev is None:
                    self.head = curr.next
                    if self.head is None:
                        self.tail = None
                else:
                    prev.next = curr.next
                    if curr.next is None:
                        self.tail = prev
                self._size -= 1
                steps.append(f"Unlinked node {curr_val} at index {index}; size is now {self._size}")
                return {
                    "deleted": True,
                    "data": curr.data,
                    "index": index,
                    "steps": steps,
                }
            prev = curr
            curr = curr.next
            index += 1

        steps.append(f"Reached NULL; key '{key}' not found")
        return {"deleted": False, "reason": "Transaction not found", "steps": steps}

    def search(self, key: str, key_field: str = "tx_ref") -> dict[str, Any]:
        """Linearly search the linked list for a transaction matching key."""
        steps: list[str] = []
        curr = self.head
        index = 0
        while curr is not None:
            curr_val = str(curr.data.get(key_field, ""))
            steps.append(f"Visited node[{index}] -> {curr_val}")
            if curr_val.lower() == str(key).lower():
                steps.append(f"Match found at index {index}")
                return {
                    "found": True,
                    "index": index,
                    "data": curr.data,
                    "comparisons": index + 1,
                    "steps": steps,
                }
            curr = curr.next
            index += 1

        steps.append("Reached NULL; target not found")
        return {
            "found": False,
            "index": -1,
            "data": None,
            "comparisons": index,
            "steps": steps,
        }

    def traverse(self) -> list[dict[str, Any]]:
        """Traverse from head to tail and return all transaction dictionaries."""
        result: list[dict[str, Any]] = []
        curr = self.head
        while curr is not None:
            result.append(curr.data)
            curr = curr.next
        return result

    def display(self) -> dict[str, Any]:
        """Return structured representation of nodes and pointers for visualization."""
        nodes: list[dict[str, Any]] = []
        curr = self.head
        index = 0
        while curr is not None:
            nodes.append(
                {
                    "index": index,
                    "data": curr.data,
                    "has_next": curr.next is not None,
                    "next_ref": curr.next.data.get("tx_ref") if curr.next else "NULL",
                }
            )
            curr = curr.next
            index += 1
        return {
            "structure": "Singly Linked List",
            "size": self._size,
            "head": self.head.data.get("tx_ref") if self.head else "NULL",
            "tail": self.tail.data.get("tx_ref") if self.tail else "NULL",
            "nodes": nodes,
            "complexities": self.COMPLEXITIES,
        }

    def clear(self) -> None:
        self.head = None
        self.tail = None
        self._size = 0
