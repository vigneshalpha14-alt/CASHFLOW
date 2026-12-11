"""Binary Search Tree implementation for transaction amount indexing."""

from __future__ import annotations
from typing import Any, Optional


class BSTNode:
    """Node in the transaction amount Binary Search Tree.

    Keyed by amount_paise; stores a list of transactions sharing that exact amount
    so duplicate amounts do not violate BST invariants or lose records.
    """

    def __init__(self, amount_paise: int, tx: dict[str, Any]) -> None:
        self.amount_paise: int = amount_paise
        self.transactions: list[dict[str, Any]] = [tx]
        self.left: Optional[BSTNode] = None
        self.right: Optional[BSTNode] = None


class TransactionBST:
    """Manual Binary Search Tree indexing transactions by monetary amount.

    Time Complexities:
        - insert: O(log n) avg / O(n) worst
        - search: O(log n) avg / O(n) worst
        - find_min / find_max: O(log n) avg / O(n) worst
        - inorder: O(n)
    """

    COMPLEXITIES = {
        "insert": "O(log n) avg / O(n) worst",
        "search": "O(log n) avg / O(n) worst",
        "find_min_max": "O(log n) avg / O(n) worst",
        "inorder": "O(n)",
        "space": "O(n)",
    }

    def __init__(self) -> None:
        self.root: Optional[BSTNode] = None
        self._node_count: int = 0
        self._tx_count: int = 0

    def __len__(self) -> int:
        return self._tx_count

    def insert(self, tx: dict[str, Any]) -> dict[str, Any]:
        """Insert a transaction keyed by its integer amount_paise."""
        amount = int(tx["amount_paise"])
        steps: list[str] = []

        if self.root is None:
            self.root = BSTNode(amount, tx)
            self._node_count = 1
            self._tx_count = 1
            steps.append(f"Tree was empty; inserted {amount} paise as root")
            return {"inserted": True, "amount_paise": amount, "steps": steps}

        curr = self.root
        while curr is not None:
            if amount == curr.amount_paise:
                curr.transactions.append(tx)
                self._tx_count += 1
                steps.append(
                    f"Matched existing amount node {amount}; appended tx (count={len(curr.transactions)})"
                )
                return {"inserted": True, "amount_paise": amount, "steps": steps}
            elif amount < curr.amount_paise:
                steps.append(f"{amount} < {curr.amount_paise} -> moved LEFT")
                if curr.left is None:
                    curr.left = BSTNode(amount, tx)
                    self._node_count += 1
                    self._tx_count += 1
                    steps.append(f"Inserted {amount} as left child of {curr.amount_paise}")
                    return {"inserted": True, "amount_paise": amount, "steps": steps}
                curr = curr.left
            else:
                steps.append(f"{amount} > {curr.amount_paise} -> moved RIGHT")
                if curr.right is None:
                    curr.right = BSTNode(amount, tx)
                    self._node_count += 1
                    self._tx_count += 1
                    steps.append(f"Inserted {amount} as right child of {curr.amount_paise}")
                    return {"inserted": True, "amount_paise": amount, "steps": steps}
                curr = curr.right

        return {"inserted": False, "amount_paise": amount, "steps": steps}

    def search(self, amount_paise: int) -> dict[str, Any]:
        """Search for transactions matching an exact amount in paise."""
        target = int(amount_paise)
        steps: list[str] = []
        curr = self.root
        comparisons = 0

        while curr is not None:
            comparisons += 1
            if target == curr.amount_paise:
                steps.append(
                    f"Step {comparisons}: Matched {target} paise ({len(curr.transactions)} record(s))"
                )
                return {
                    "found": True,
                    "amount_paise": target,
                    "transactions": curr.transactions,
                    "comparisons": comparisons,
                    "steps": steps,
                }
            elif target < curr.amount_paise:
                steps.append(f"Step {comparisons}: {target} < {curr.amount_paise} -> branch LEFT")
                curr = curr.left
            else:
                steps.append(f"Step {comparisons}: {target} > {curr.amount_paise} -> branch RIGHT")
                curr = curr.right

        steps.append(f"Reached NULL after {comparisons} comparison(s); {target} not found")
        return {
            "found": False,
            "amount_paise": target,
            "transactions": [],
            "comparisons": comparisons,
            "steps": steps,
        }

    def inorder_traversal(self) -> list[dict[str, Any]]:
        """Return transactions sorted ascending by amount_paise using iterative/recursive inorder."""
        ordered: list[dict[str, Any]] = []

        def _inorder(node: Optional[BSTNode]) -> None:
            if node is None:
                return
            _inorder(node.left)
            for tx in node.transactions:
                ordered.append(tx)
            _inorder(node.right)

        _inorder(self.root)
        return ordered

    def inorder_amounts(self) -> list[int]:
        """Return unique sorted amounts via inorder traversal."""
        amounts: list[int] = []

        def _walk(node: Optional[BSTNode]) -> None:
            if node is None:
                return
            _walk(node.left)
            amounts.append(node.amount_paise)
            _walk(node.right)

        _walk(self.root)
        return amounts

    def find_min(self) -> Optional[dict[str, Any]]:
        """Find the minimum transaction amount node (leftmost node)."""
        if self.root is None:
            return None
        curr = self.root
        while curr.left is not None:
            curr = curr.left
        return {"amount_paise": curr.amount_paise, "transactions": curr.transactions}

    def find_max(self) -> Optional[dict[str, Any]]:
        """Find the maximum transaction amount node (rightmost node)."""
        if self.root is None:
            return None
        curr = self.root
        while curr.right is not None:
            curr = curr.right
        return {"amount_paise": curr.amount_paise, "transactions": curr.transactions}

    def delete_amount(self, amount_paise: int) -> dict[str, Any]:
        """Delete an amount node from the BST (used in DS Laboratory)."""
        target = int(amount_paise)
        steps: list[str] = []
        deleted_flag = False
        removed_tx_count = 0

        def _min_node(node: BSTNode) -> BSTNode:
            while node.left is not None:
                node = node.left
            return node

        def _delete(node: Optional[BSTNode], key: int) -> Optional[BSTNode]:
            nonlocal deleted_flag, removed_tx_count
            if node is None:
                steps.append(f"Reached NULL; {key} not found")
                return None
            if key < node.amount_paise:
                steps.append(f"{key} < {node.amount_paise} -> search LEFT")
                node.left = _delete(node.left, key)
            elif key > node.amount_paise:
                steps.append(f"{key} > {node.amount_paise} -> search RIGHT")
                node.right = _delete(node.right, key)
            else:
                deleted_flag = True
                removed_tx_count = len(node.transactions)
                if node.left is None and node.right is None:
                    steps.append(f"Deleted leaf node {key}")
                    return None
                if node.left is None:
                    steps.append(f"Replaced {key} with its right child")
                    return node.right
                if node.right is None:
                    steps.append(f"Replaced {key} with its left child")
                    return node.left
                successor = _min_node(node.right)
                steps.append(
                    f"Node {key} has 2 children; replaced with inorder successor {successor.amount_paise}"
                )
                node.amount_paise = successor.amount_paise
                node.transactions = successor.transactions
                # Remove successor node cleanly without inflating removed_tx_count
                saved_count = removed_tx_count
                node.right = _delete(node.right, successor.amount_paise)
                removed_tx_count = saved_count
            return node

        self.root = _delete(self.root, target)
        if deleted_flag:
            self._node_count -= 1
            self._tx_count -= removed_tx_count
        return {"deleted": deleted_flag, "amount_paise": target, "steps": steps}

    def _serialize_tree(self, node: Optional[BSTNode]) -> Optional[dict[str, Any]]:
        if node is None:
            return None
        return {
            "amount_paise": node.amount_paise,
            "amount_inr": round(node.amount_paise / 100, 2),
            "count": len(node.transactions),
            "tx_refs": [tx.get("tx_ref", "") for tx in node.transactions],
            "left": self._serialize_tree(node.left),
            "right": self._serialize_tree(node.right),
        }

    def display(self) -> dict[str, Any]:
        """Return serialized tree, sorted inorder values, and min/max metadata."""
        min_res = self.find_min()
        max_res = self.find_max()
        return {
            "structure": "Binary Search Tree (Amount Indexing)",
            "unique_amounts": self._node_count,
            "total_transactions": self._tx_count,
            "min_amount_paise": min_res["amount_paise"] if min_res else None,
            "max_amount_paise": max_res["amount_paise"] if max_res else None,
            "inorder_amounts": self.inorder_amounts(),
            "inorder_transactions": self.inorder_traversal(),
            "tree": self._serialize_tree(self.root),
            "complexities": self.COMPLEXITIES,
        }

    def clear(self) -> None:
        self.root = None
        self._node_count = 0
        self._tx_count = 0
