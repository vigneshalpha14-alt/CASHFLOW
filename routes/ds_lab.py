"""Interactive DS Laboratory routes wired directly to Python Data Structures."""

from __future__ import annotations
import secrets
from typing import Any
from flask import Blueprint, jsonify, render_template, request, session

from data_structures.binary_search_tree import TransactionBST
from data_structures.hash_table import WalletHashTable
from data_structures.linked_list import TransactionLinkedList
from data_structures.priority_queue import TransactionPriorityQueue
from data_structures.queue import PendingTransactionQueue
from data_structures.sorting_algorithms import sort_transactions
from data_structures.stack import UndoOperationStack
from database.db import get_db
from models.transaction import get_all_transactions, get_transactions_for_wallet
from models.wallet import format_inr
from routes import get_current_user, login_required

ds_lab_bp = Blueprint("ds_lab", __name__)

# Per-session live DS sandbox registry backed by actual Python data structure instances
_LAB_SANDBOXES: dict[str, dict[str, Any]] = {}


def _get_lab_key() -> str:
    if "ds_lab_id" not in session:
        session["ds_lab_id"] = secrets.token_hex(8)
    return session["ds_lab_id"]


def _seed_sandbox_from_db(conn, wallet_id: int | None) -> dict[str, Any]:
    txs = (
        get_transactions_for_wallet(conn, wallet_id, limit=12)
        if wallet_id is not None
        else get_all_transactions(conn, limit=12)
    )
    if not txs:
        txs = [
            {"tx_ref": "TXN1001", "amount_paise": 50000, "display_type": "Money Added", "created_at": "2026-12-01 10:00:00"},
            {"tx_ref": "TXN1002", "amount_paise": 125000, "display_type": "Money Sent", "created_at": "2026-12-02 12:30:00"},
            {"tx_ref": "TXN1003", "amount_paise": 35000, "display_type": "Money Received", "created_at": "2026-12-03 14:15:00"},
            {"tx_ref": "TXN1004", "amount_paise": 250000, "display_type": "Money Sent", "created_at": "2026-12-04 17:45:00"},
            {"tx_ref": "TXN1005", "amount_paise": 80000, "display_type": "Money Withdrawn", "created_at": "2026-12-05 09:20:00"},
        ]

    ll = TransactionLinkedList()
    for tx in reversed(txs[:8]):
        ll.insert_at_head(
            {
                "tx_ref": tx["tx_ref"],
                "amount_paise": tx["amount_paise"],
                "amount_formatted": format_inr(tx["amount_paise"]),
                "display_type": tx.get("display_type", tx.get("tx_type", "Transfer")),
            }
        )

    stack = UndoOperationStack(max_capacity=20)
    for tx in txs[:5]:
        stack.push(
            {
                "tx_ref": tx["tx_ref"],
                "label": f"{tx.get('display_type', 'Tx')} {format_inr(tx['amount_paise'])}",
                "amount_paise": tx["amount_paise"],
                "amount_formatted": format_inr(tx["amount_paise"]),
            }
        )

    queue = PendingTransactionQueue()
    pending_rows = conn.execute(
        """
        SELECT pt.*, t.tx_ref
        FROM pending_transactions pt
        JOIN transactions t ON t.id = pt.tx_id
        WHERE pt.status = 'Pending'
        ORDER BY pt.enqueued_at ASC LIMIT 8
        """
    ).fetchall()
    if pending_rows:
        for row in pending_rows:
            queue.enqueue(
                {
                    "tx_ref": row["tx_ref"],
                    "amount_paise": row["amount_paise"],
                    "amount_formatted": format_inr(row["amount_paise"]),
                    "priority": row["priority"],
                    "description": row["description"],
                }
            )
    else:
        for tx in txs[:4]:
            queue.enqueue(
                {
                    "tx_ref": tx["tx_ref"],
                    "amount_paise": tx["amount_paise"],
                    "amount_formatted": format_inr(tx["amount_paise"]),
                    "priority": 3,
                    "description": tx.get("description", "Simulated Queue Item"),
                }
            )

    ht = WalletHashTable(capacity=11, auto_rehash=False)
    wallets = conn.execute(
        """
        SELECT w.wallet_code, u.username, u.full_name, w.balance_paise
        FROM wallets w JOIN users u ON u.id = w.user_id
        ORDER BY w.id ASC LIMIT 12
        """
    ).fetchall()
    for w in wallets:
        ht.insert(
            w["wallet_code"],
            {
                "wallet_code": w["wallet_code"],
                "username": w["username"],
                "full_name": w["full_name"],
                "balance_formatted": format_inr(w["balance_paise"]),
            },
        )

    bst = TransactionBST()
    for tx in txs[:9]:
        bst.insert(
            {
                "tx_ref": tx["tx_ref"],
                "amount_paise": tx["amount_paise"],
                "amount_formatted": format_inr(tx["amount_paise"]),
                "display_type": tx.get("display_type", tx.get("tx_type", "Tx")),
            }
        )

    pq = TransactionPriorityQueue()
    for idx, tx in enumerate(txs[:6]):
        prio = [8, 3, 10, 5, 7, 2][idx % 6]
        pq.insert(
            {
                "tx_ref": tx["tx_ref"],
                "amount_paise": tx["amount_paise"],
                "amount_formatted": format_inr(tx["amount_paise"]),
            },
            priority=prio,
        )

    return {
        "linked_list": ll,
        "stack": stack,
        "queue": queue,
        "hash_table": ht,
        "bst": bst,
        "priority_queue": pq,
    }


def _get_sandbox(user_wallet_id: int | None) -> dict[str, Any]:
    key = _get_lab_key()
    if key not in _LAB_SANDBOXES:
        _LAB_SANDBOXES[key] = _seed_sandbox_from_db(get_db(), user_wallet_id)
    return _LAB_SANDBOXES[key]


def _serialize_sandbox(sb: dict[str, Any]) -> dict[str, Any]:
    return {
        "linked_list": sb["linked_list"].display(),
        "stack": sb["stack"].display(),
        "queue": sb["queue"].display(),
        "hash_table": sb["hash_table"].display(),
        "bst": sb["bst"].display(),
        "priority_queue": sb["priority_queue"].display(),
    }


@ds_lab_bp.route("/ds-lab")
@login_required
def laboratory():
    """Interactive DS Laboratory page."""
    user = get_current_user()
    assert user is not None
    sb = _get_sandbox(user["wallet_id"])
    return render_template("ds_lab.html", user=user, initial_state=_serialize_sandbox(sb))


@ds_lab_bp.route("/api/ds-lab/state")
@login_required
def api_state():
    user = get_current_user()
    assert user is not None
    sb = _get_sandbox(user["wallet_id"])
    return jsonify(_serialize_sandbox(sb))


@ds_lab_bp.route("/api/ds-lab/reset-all", methods=["POST"])
@login_required
def api_reset_all():
    user = get_current_user()
    assert user is not None
    key = _get_lab_key()
    _LAB_SANDBOXES[key] = _seed_sandbox_from_db(get_db(), user["wallet_id"])
    return jsonify(
        {
            "message": "All data structures reloaded from live SQLite records.",
            "state": _serialize_sandbox(_LAB_SANDBOXES[key]),
        }
    )


@ds_lab_bp.route("/api/ds-lab/linked-list/<action>", methods=["POST"])
@login_required
def api_linked_list(action: str):
    user = get_current_user()
    assert user is not None
    sb = _get_sandbox(user["wallet_id"])
    ll: TransactionLinkedList = sb["linked_list"]
    payload = request.get_json(silent=True) or {}

    if action == "insert":
        tx_ref = (payload.get("tx_ref") or f"TXN{secrets.token_hex(3).upper()}").strip()
        amount_inr = float(payload.get("amount_inr") or 500)
        amount_paise = max(100, int(round(amount_inr * 100)))
        position = payload.get("position", "head")
        node_data = {
            "tx_ref": tx_ref,
            "amount_paise": amount_paise,
            "amount_formatted": format_inr(amount_paise),
            "display_type": payload.get("tx_type", "Simulated"),
        }
        res = ll.insert_at_head(node_data) if position == "head" else ll.insert_at_tail(node_data)
    elif action == "delete":
        tx_ref = (payload.get("tx_ref") or "").strip()
        res = ll.delete(tx_ref, key_field="tx_ref")
    elif action == "search":
        tx_ref = (payload.get("tx_ref") or "").strip()
        res = ll.search(tx_ref, key_field="tx_ref")
    elif action == "reset":
        ll.clear()
        res = {"steps": ["Cleared all nodes from Singly Linked List (head = NULL, tail = NULL)"]}
    else:
        return jsonify({"error": "Unsupported Linked List action"}), 400

    return jsonify({"result": res, "state": ll.display()})


@ds_lab_bp.route("/api/ds-lab/stack/<action>", methods=["POST"])
@login_required
def api_stack(action: str):
    user = get_current_user()
    assert user is not None
    sb = _get_sandbox(user["wallet_id"])
    stack: UndoOperationStack = sb["stack"]
    payload = request.get_json(silent=True) or {}

    if action == "push":
        tx_ref = (payload.get("tx_ref") or f"OP{secrets.token_hex(2).upper()}").strip()
        amount_inr = float(payload.get("amount_inr") or 250)
        amount_paise = max(100, int(round(amount_inr * 100)))
        op_label = (payload.get("label") or f"Tx {format_inr(amount_paise)}").strip()
        res = stack.push(
            {
                "tx_ref": tx_ref,
                "label": op_label,
                "amount_paise": amount_paise,
                "amount_formatted": format_inr(amount_paise),
            }
        )
    elif action == "pop":
        res = stack.pop()
    elif action == "reset":
        stack.clear()
        res = {"steps": ["Cleared LIFO Stack (top = NULL)"]}
    else:
        return jsonify({"error": "Unsupported Stack action"}), 400

    return jsonify({"result": res, "state": stack.display()})


@ds_lab_bp.route("/api/ds-lab/queue/<action>", methods=["POST"])
@login_required
def api_queue(action: str):
    user = get_current_user()
    assert user is not None
    sb = _get_sandbox(user["wallet_id"])
    q: PendingTransactionQueue = sb["queue"]
    payload = request.get_json(silent=True) or {}

    if action == "enqueue":
        tx_ref = (payload.get("tx_ref") or f"QTX{secrets.token_hex(2).upper()}").strip()
        amount_inr = float(payload.get("amount_inr") or 400)
        amount_paise = max(100, int(round(amount_inr * 100)))
        res = q.enqueue(
            {
                "tx_ref": tx_ref,
                "amount_paise": amount_paise,
                "amount_formatted": format_inr(amount_paise),
                "description": payload.get("description", "Pending Transfer"),
            }
        )
    elif action == "dequeue":
        res = q.dequeue()
    elif action == "reset":
        q.clear()
        res = {"steps": ["Cleared FIFO Queue (front = NULL, rear = NULL)"]}
    else:
        return jsonify({"error": "Unsupported Queue action"}), 400

    return jsonify({"result": res, "state": q.display()})


@ds_lab_bp.route("/api/ds-lab/hash-table/<action>", methods=["POST"])
@login_required
def api_hash_table(action: str):
    user = get_current_user()
    assert user is not None
    sb = _get_sandbox(user["wallet_id"])
    ht: WalletHashTable = sb["hash_table"]
    payload = request.get_json(silent=True) or {}

    if action == "insert":
        key = (payload.get("key") or f"CFW{secrets.randbelow(900) + 100}").strip()
        name = (payload.get("name") or "Demo User").strip()
        res = ht.insert(
            key,
            {
                "wallet_code": key.upper(),
                "username": name.lower().replace(" ", "_"),
                "full_name": name,
                "balance_formatted": format_inr(int(float(payload.get("balance_inr") or 1000) * 100)),
            },
        )
    elif action == "search":
        key = (payload.get("key") or "").strip()
        res = ht.search(key)
    elif action == "delete":
        key = (payload.get("key") or "").strip()
        res = ht.delete(key)
    elif action == "reset":
        ht.clear()
        res = {"steps": ["Cleared all hash table buckets"]}
    else:
        return jsonify({"error": "Unsupported Hash Table action"}), 400

    return jsonify({"result": res, "state": ht.display()})


@ds_lab_bp.route("/api/ds-lab/bst/<action>", methods=["POST"])
@login_required
def api_bst(action: str):
    user = get_current_user()
    assert user is not None
    sb = _get_sandbox(user["wallet_id"])
    bst: TransactionBST = sb["bst"]
    payload = request.get_json(silent=True) or {}

    if action == "insert":
        amount_inr = float(payload.get("amount_inr") or 750)
        amount_paise = max(100, int(round(amount_inr * 100)))
        tx_ref = (payload.get("tx_ref") or f"BST{secrets.token_hex(2).upper()}").strip()
        res = bst.insert(
            {
                "tx_ref": tx_ref,
                "amount_paise": amount_paise,
                "amount_formatted": format_inr(amount_paise),
                "display_type": "BST Node",
            }
        )
    elif action == "search":
        amount_inr = float(payload.get("amount_inr") or 0)
        amount_paise = int(round(amount_inr * 100))
        res = bst.search(amount_paise)
    elif action == "delete":
        amount_inr = float(payload.get("amount_inr") or 0)
        amount_paise = int(round(amount_inr * 100))
        res = bst.delete_amount(amount_paise)
    elif action == "reset":
        bst.clear()
        res = {"steps": ["Cleared Binary Search Tree (root = NULL)"]}
    else:
        return jsonify({"error": "Unsupported BST action"}), 400

    return jsonify({"result": res, "state": bst.display()})


@ds_lab_bp.route("/api/ds-lab/priority-queue/<action>", methods=["POST"])
@login_required
def api_priority_queue(action: str):
    user = get_current_user()
    assert user is not None
    sb = _get_sandbox(user["wallet_id"])
    pq: TransactionPriorityQueue = sb["priority_queue"]
    payload = request.get_json(silent=True) or {}

    if action == "insert":
        tx_ref = (payload.get("tx_ref") or f"PQ{secrets.token_hex(2).upper()}").strip()
        priority = int(payload.get("priority") or 5)
        amount_inr = float(payload.get("amount_inr") or 900)
        amount_paise = max(100, int(round(amount_inr * 100)))
        res = pq.insert(
            {
                "tx_ref": tx_ref,
                "amount_paise": amount_paise,
                "amount_formatted": format_inr(amount_paise),
            },
            priority=priority,
        )
    elif action == "extract_max":
        res = pq.extract_max()
    elif action == "reset":
        pq.clear()
        res = {"steps": ["Cleared Max-Heap Priority Queue"]}
    else:
        return jsonify({"error": "Unsupported Priority Queue action"}), 400

    return jsonify({"result": res, "state": pq.display()})


@ds_lab_bp.route("/api/ds-lab/sort", methods=["POST"])
@login_required
def api_sort():
    """Run Bubble, Selection, Merge, or Quick Sort on DB transactions or custom amounts."""
    user = get_current_user()
    assert user is not None
    conn = get_db()
    payload = request.get_json(silent=True) or {}
    algorithm = payload.get("algorithm", "merge")
    key = payload.get("key", "amount_paise")
    reverse = bool(payload.get("reverse", False))
    custom_raw = (payload.get("custom_amounts") or "").strip()

    if custom_raw:
        records = []
        for idx, token in enumerate(custom_raw.split(",")):
            token = token.strip()
            if not token:
                continue
            try:
                val_inr = float(token)
                paise = max(100, int(round(val_inr * 100)))
                records.append(
                    {
                        "tx_ref": f"SIM{idx + 1:03d}",
                        "amount_paise": paise,
                        "amount_formatted": format_inr(paise),
                        "created_at": f"2026-12-{10 + idx:02d} 12:00:00",
                        "display_type": "Simulated",
                    }
                )
            except ValueError:
                continue
    else:
        records = get_transactions_for_wallet(conn, user["wallet_id"], limit=20)
        if not records:
            records = get_all_transactions(conn, limit=20)

    sorted_items, stats = sort_transactions(records, algorithm=algorithm, key=key, reverse=reverse)
    return jsonify(
        {
            "input_preview": [
                {
                    "tx_ref": r["tx_ref"],
                    "amount_paise": r["amount_paise"],
                    "amount_formatted": format_inr(r["amount_paise"]),
                    "created_at": r.get("created_at", ""),
                }
                for r in records
            ],
            "sorted_items": [
                {
                    "tx_ref": r["tx_ref"],
                    "amount_paise": r["amount_paise"],
                    "amount_formatted": format_inr(r["amount_paise"]),
                    "created_at": r.get("created_at", ""),
                    "display_type": r.get("display_type", r.get("tx_type", "")),
                }
                for r in sorted_items
            ],
            "stats": stats,
        }
    )
