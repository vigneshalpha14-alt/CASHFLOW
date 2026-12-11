"""Binary Max-Heap Priority Queue implementation for priority-based transaction processing."""

from __future__ import annotations
from typing import Any, Optional


class PriorityQueueNode:
    """Wrapper item with priority score and insertion sequence for stable tie-breaking."""

    def __init__(self, priority: int, seq: int, data: dict[str, Any]) -> None:
        self.priority: int = priority
        self.seq: int = seq
        self.data: dict[str, Any] = data

    def has_higher_priority_than(self, other: PriorityQueueNode) -> bool:
        if self.priority != other.priority:
            return self.priority > other.priority
        # Lower sequence number means inserted earlier (FIFO tie-breaker)
        return self.seq < other.seq


class TransactionPriorityQueue:
    """Manual Max-Heap Priority Queue (without heapq).

    Higher priority integers are processed first (e.g., 10 = Urgent, 1 = Low).

    Time Complexities:
        - insert: O(log n)
        - extract_max: O(log n)
        - peek: O(1)
        - display: O(n)
    """

    COMPLEXITIES = {
        "insert": "O(log n)",
        "extract_max": "O(log n)",
        "peek": "O(1)",
        "display": "O(n)",
        "space": "O(n)",
    }

    def __init__(self) -> None:
        self._heap: list[PriorityQueueNode] = []
        self._seq_counter: int = 0

    def __len__(self) -> int:
        return len(self._heap)

    def is_empty(self) -> bool:
        return len(self._heap) == 0

    def _heapify_up(self, index: int, steps: list[str]) -> None:
        while index > 0:
            parent = (index - 1) // 2
            if self._heap[index].has_higher_priority_than(self._heap[parent]):
                steps.append(
                    f"Sift up: swapped idx {index} (P={self._heap[index].priority}) "
                    f"with parent idx {parent} (P={self._heap[parent].priority})"
                )
                self._heap[index], self._heap[parent] = self._heap[parent], self._heap[index]
                index = parent
            else:
                break

    def _heapify_down(self, index: int, steps: list[str]) -> None:
        n = len(self._heap)
        while True:
            largest = index
            left = 2 * index + 1
            right = 2 * index + 2

            if left < n and self._heap[left].has_higher_priority_than(self._heap[largest]):
                largest = left
            if right < n and self._heap[right].has_higher_priority_than(self._heap[largest]):
                largest = right

            if largest != index:
                steps.append(
                    f"Sift down: swapped idx {index} (P={self._heap[index].priority}) "
                    f"with child idx {largest} (P={self._heap[largest].priority})"
                )
                self._heap[index], self._heap[largest] = self._heap[largest], self._heap[index]
                index = largest
            else:
                break

    def insert(self, data: dict[str, Any], priority: int = 5) -> dict[str, Any]:
        """Insert a transaction with a given priority (1-10) in O(log n)."""
        prio = max(1, min(10, int(priority)))
        node = PriorityQueueNode(prio, self._seq_counter, data)
        self._seq_counter += 1
        self._heap.append(node)
        steps = [
            f"Appended {data.get('tx_ref', 'TX')} (Priority={prio}) at heap index {len(self._heap) - 1}"
        ]
        self._heapify_up(len(self._heap) - 1, steps)
        return {
            "inserted": True,
            "priority": prio,
            "size": len(self._heap),
            "steps": steps,
        }

    def extract_max(self) -> dict[str, Any]:
        """Remove and return the highest-priority transaction in O(log n)."""
        if not self._heap:
            return {
                "extracted": False,
                "data": None,
                "reason": "Priority queue is empty",
                "steps": ["Heap is empty; nothing to extract"],
            }

        top_node = self._heap[0]
        steps = [
            f"Selected root {top_node.data.get('tx_ref', 'TX')} (Priority={top_node.priority})"
        ]

        last_node = self._heap.pop()
        if self._heap:
            self._heap[0] = last_node
            steps.append(
                f"Moved last heap element (Priority={last_node.priority}) to root idx 0"
            )
            self._heapify_down(0, steps)

        return {
            "extracted": True,
            "priority": top_node.priority,
            "data": top_node.data,
            "size": len(self._heap),
            "steps": steps,
        }

    def peek(self) -> Optional[dict[str, Any]]:
        if not self._heap:
            return None
        return {"priority": self._heap[0].priority, "data": self._heap[0].data}

    def display(self) -> dict[str, Any]:
        """Return heap array representation and ordered preview."""
        heap_items = [
            {
                "heap_index": idx,
                "priority": node.priority,
                "seq": node.seq,
                "data": node.data,
            }
            for idx, node in enumerate(self._heap)
        ]
        return {
            "structure": "Max-Heap Priority Queue",
            "size": len(self._heap),
            "highest": heap_items[0] if heap_items else None,
            "heap": heap_items,
            "complexities": self.COMPLEXITIES,
        }

    def clear(self) -> None:
        self._heap.clear()
        self._seq_counter = 0
