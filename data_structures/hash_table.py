"""Hash Table with Separate Chaining for fast CashFlow user & wallet lookup."""

from __future__ import annotations
from typing import Any, Optional


class HashNode:
    """Chained node stored inside a hash table bucket."""

    def __init__(self, key: str, value: dict[str, Any]) -> None:
        self.key: str = key
        self.value: dict[str, Any] = value
        self.next: Optional[HashNode] = None


class WalletHashTable:
    """Manual Hash Table using polynomial rolling hash and separate chaining.

    Time Complexities:
        - insert: O(1) average, O(n) worst case (all keys collide)
        - search: O(1) average, O(n) worst case
        - delete: O(1) average, O(n) worst case
    """

    COMPLEXITIES = {
        "insert": "O(1) avg / O(n) worst",
        "search": "O(1) avg / O(n) worst",
        "delete": "O(1) avg / O(n) worst",
        "space": "O(n + m)",
    }

    def __init__(self, capacity: int = 11, auto_rehash: bool = False) -> None:
        self.capacity: int = max(5, capacity)
        self.auto_rehash: bool = auto_rehash
        self.buckets: list[Optional[HashNode]] = [None] * self.capacity
        self._size: int = 0
        self.collisions: int = 0

    def __len__(self) -> int:
        return self._size

    def _hash(self, key: str) -> int:
        """Compute deterministic bucket index using polynomial rolling hash."""
        normalized = str(key).strip().upper()
        hash_val = 0
        prime = 31
        for ch in normalized:
            hash_val = (hash_val * prime + ord(ch)) % self.capacity
        return hash_val

    def _rehash(self) -> None:
        """Double capacity to next odd size and re-insert all existing entries."""
        old_buckets = self.buckets
        self.capacity = self.capacity * 2 + 1
        self.buckets = [None] * self.capacity
        self._size = 0
        self.collisions = 0
        for head in old_buckets:
            curr = head
            while curr is not None:
                self.insert(curr.key, curr.value)
                curr = curr.next

    def insert(self, key: str, value: dict[str, Any]) -> dict[str, Any]:
        """Insert or update a user/wallet entry, chaining collisions cleanly."""
        norm_key = str(key).strip().upper()
        idx = self._hash(norm_key)
        steps = [f"Computed hash('{norm_key}') % {self.capacity} = bucket {idx}"]

        curr = self.buckets[idx]
        if curr is None:
            self.buckets[idx] = HashNode(norm_key, value)
            self._size += 1
            steps.append(f"Bucket {idx} was empty; inserted directly")
        else:
            chain_len = 0
            while curr is not None:
                if curr.key == norm_key:
                    curr.value = value
                    steps.append(f"Key '{norm_key}' matched at chain pos {chain_len}; updated value")
                    return {
                        "inserted": True,
                        "updated": True,
                        "bucket_index": idx,
                        "collision": False,
                        "steps": steps,
                    }
                if curr.next is None:
                    break
                curr = curr.next
                chain_len += 1

            curr.next = HashNode(norm_key, value)
            self._size += 1
            self.collisions += 1
            steps.append(
                f"Collision at bucket {idx}! Chained '{norm_key}' at tail (chain length {chain_len + 2})"
            )

        if self.auto_rehash and (self._size / self.capacity) > 0.75:
            self._rehash()
            steps.append(f"Load factor exceeded 0.75; rehashed to capacity {self.capacity}")

        return {
            "inserted": True,
            "updated": False,
            "bucket_index": idx,
            "collision": len(steps) > 2 and "Collision" in steps[-1],
            "steps": steps,
        }

    def search(self, key: str) -> dict[str, Any]:
        """Lookup a wallet ID or username via its hash bucket chain."""
        norm_key = str(key).strip().upper()
        idx = self._hash(norm_key)
        steps = [f"Computed hash('{norm_key}') % {self.capacity} = bucket {idx}"]

        curr = self.buckets[idx]
        chain_pos = 0
        while curr is not None:
            steps.append(f"Bucket {idx}[{chain_pos}]: compared against '{curr.key}'")
            if curr.key == norm_key:
                steps.append(f"Found '{norm_key}' at bucket {idx}, chain position {chain_pos}")
                return {
                    "found": True,
                    "bucket_index": idx,
                    "chain_pos": chain_pos,
                    "value": curr.value,
                    "comparisons": chain_pos + 1,
                    "steps": steps,
                }
            curr = curr.next
            chain_pos += 1

        steps.append(f"Reached end of bucket {idx} chain; '{norm_key}' not found")
        return {
            "found": False,
            "bucket_index": idx,
            "chain_pos": -1,
            "value": None,
            "comparisons": chain_pos,
            "steps": steps,
        }

    def delete(self, key: str, permit: bool = True) -> dict[str, Any]:
        """Delete an entry from its hash bucket chain if permitted."""
        if not permit:
            return {
                "deleted": False,
                "reason": "Deletion not permitted for protected wallet entry",
                "steps": ["Deletion blocked by permission policy"],
            }

        norm_key = str(key).strip().upper()
        idx = self._hash(norm_key)
        steps = [f"Computed hash('{norm_key}') % {self.capacity} = bucket {idx}"]

        prev: Optional[HashNode] = None
        curr = self.buckets[idx]
        chain_pos = 0

        while curr is not None:
            steps.append(f"Bucket {idx}[{chain_pos}]: inspected '{curr.key}'")
            if curr.key == norm_key:
                if prev is None:
                    self.buckets[idx] = curr.next
                else:
                    prev.next = curr.next
                self._size -= 1
                steps.append(f"Removed '{norm_key}' from bucket {idx}")
                return {
                    "deleted": True,
                    "bucket_index": idx,
                    "value": curr.value,
                    "steps": steps,
                }
            prev = curr
            curr = curr.next
            chain_pos += 1

        steps.append(f"Key '{norm_key}' not found in bucket {idx}")
        return {"deleted": False, "reason": "Key not found", "steps": steps}

    def display(self) -> dict[str, Any]:
        """Return full bucket-by-bucket state for visualization."""
        bucket_list: list[dict[str, Any]] = []
        non_empty = 0
        for idx, head in enumerate(self.buckets):
            chain: list[dict[str, Any]] = []
            curr = head
            while curr is not None:
                chain.append({"key": curr.key, "value": curr.value})
                curr = curr.next
            if chain:
                non_empty += 1
            bucket_list.append(
                {
                    "index": idx,
                    "chain": chain,
                    "has_collision": len(chain) > 1,
                }
            )

        return {
            "structure": "Hash Table (Separate Chaining)",
            "capacity": self.capacity,
            "size": self._size,
            "load_factor": round(self._size / self.capacity, 3),
            "collisions": self.collisions,
            "non_empty_buckets": non_empty,
            "buckets": bucket_list,
            "complexities": self.COMPLEXITIES,
        }

    def clear(self) -> None:
        self.buckets = [None] * self.capacity
        self._size = 0
        self.collisions = 0
