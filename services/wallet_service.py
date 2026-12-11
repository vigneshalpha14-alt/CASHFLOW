"""Core atomic wallet operations, Queue/PriorityQueue processing, and Stack Undo."""

from __future__ import annotations
import sqlite3
from typing import Any, Optional

from config import Config
from data_structures.priority_queue import TransactionPriorityQueue
from data_structures.queue import PendingTransactionQueue
from data_structures.stack import UndoOperationStack
from models.transaction import generate_tx_ref, get_transaction_by_id
from models.wallet import (
    format_inr,
    get_wallet_by_id,
    get_wallet_by_user_id,
    lookup_recipient_via_hash_table,
    parse_amount_to_paise,
)
from services.notification_service import check_and_notify_low_balance, create_notification


def _evaluate_suspicious_activity(
    conn: sqlite3.Connection,
    wallet_id: int,
    amount_paise: int,
    is_failed: bool = False,
) -> tuple[int, str]:
    """Detect suspicious large amounts or repeated failed transaction attempts."""
    reasons: list[str] = []
    if amount_paise >= Config.SUSPICIOUS_AMOUNT_THRESHOLD_PAISE:
        reasons.append(
            f"High-value transaction ({format_inr(amount_paise)}) >= "
            f"{format_inr(Config.SUSPICIOUS_AMOUNT_THRESHOLD_PAISE)} threshold"
        )

    if is_failed:
        row = conn.execute(
            """
            SELECT COUNT(*) AS cnt FROM transactions
            WHERE sender_wallet_id = ?
              AND status = 'Failed'
              AND created_at >= datetime('now', 'localtime', '-1 hour')
            """,
            (wallet_id,),
        ).fetchone()
        recent_fails = int(row["cnt"]) if row else 0
        if recent_fails + 1 >= Config.FAILED_ATTEMPT_THRESHOLD:
            reasons.append(
                f"Repeated failed attempts detected ({recent_fails + 1} in the last hour)"
            )

    if reasons:
        return 1, "; ".join(reasons)
    return 0, ""


def _record_failed_attempt(
    conn: sqlite3.Connection,
    sender_wallet: dict[str, Any],
    receiver_wallet_id: Optional[int],
    amount_paise: int,
    tx_type: str,
    category: str,
    description: str,
    reason: str,
) -> dict[str, Any]:
    """Persist a Failed transaction record and notify user / flag repeated failures."""
    is_suspicious, susp_reason = _evaluate_suspicious_activity(
        conn, sender_wallet["id"], amount_paise, is_failed=True
    )
    full_reason = f"{reason}" + (f" | {susp_reason}" if susp_reason else "")
    tx_ref = generate_tx_ref()
    cursor = conn.execute(
        """
        INSERT INTO transactions (
            tx_ref, sender_wallet_id, receiver_wallet_id, amount_paise, tx_type,
            category, description, status, is_suspicious, suspicious_reason
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Failed', ?, ?)
        """,
        (
            tx_ref,
            sender_wallet["id"],
            receiver_wallet_id,
            max(100, amount_paise),
            tx_type,
            category or "General",
            f"{description} [Failed: {reason}]".strip(),
            is_suspicious,
            full_reason if is_suspicious else reason,
        ),
    )
    tx_id = int(cursor.lastrowid)
    create_notification(
        conn,
        user_id=sender_wallet["user_id"],
        notif_type="failed",
        title="Transaction Failed",
        message=f"{tx_type} of {format_inr(amount_paise)} ({tx_ref}) failed: {reason}",
        tx_id=tx_id,
    )
    if is_suspicious:
        create_notification(
            conn,
            user_id=sender_wallet["user_id"],
            notif_type="security",
            title="Suspicious Activity Alert",
            message=susp_reason,
            tx_id=tx_id,
        )
    conn.commit()
    return {"tx_id": tx_id, "tx_ref": tx_ref, "is_suspicious": bool(is_suspicious)}


def _push_undo_entry(
    conn: sqlite3.Connection, user_id: int, tx_id: int, label: str, amount_paise: int
) -> None:
    conn.execute(
        """
        INSERT INTO undo_stack_entries (user_id, tx_id, operation_label, amount_paise)
        VALUES (?, ?, ?, ?)
        """,
        (user_id, tx_id, label, amount_paise),
    )


def add_money(
    conn: sqlite3.Connection,
    user_id: int,
    raw_amount: Any,
    category: str = "Top-Up",
    description: str = "Added funds to CashFlow wallet",
    idempotency_key: Optional[str] = None,
) -> dict[str, Any]:
    """Atomically credit funds to a user's wallet and log Money Added transaction."""
    ok, amount_paise, err = parse_amount_to_paise(raw_amount)
    if not ok:
        return {"success": False, "error": err}

    if idempotency_key:
        dup = conn.execute(
            "SELECT id, tx_ref FROM transactions WHERE idempotency_key = ?",
            (idempotency_key,),
        ).fetchone()
        if dup:
            return {
                "success": False,
                "error": f"Duplicate transaction prevented (already processed as {dup['tx_ref']}).",
                "duplicate": True,
            }

    wallet = get_wallet_by_user_id(conn, user_id)
    if not wallet:
        return {"success": False, "error": "Wallet not found."}
    if not wallet["is_active"] or wallet["status"] != "active":
        return {"success": False, "error": "Wallet is frozen or account is suspended."}

    is_suspicious, susp_reason = _evaluate_suspicious_activity(conn, wallet["id"], amount_paise)
    tx_ref = generate_tx_ref()

    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(
            """
            UPDATE wallets
            SET balance_paise = balance_paise + ?, updated_at = datetime('now', 'localtime')
            WHERE id = ?
            """,
            (amount_paise, wallet["id"]),
        )
        cursor = conn.execute(
            """
            INSERT INTO transactions (
                tx_ref, sender_wallet_id, receiver_wallet_id, amount_paise, tx_type,
                category, description, status, idempotency_key, is_suspicious, suspicious_reason
            ) VALUES (?, NULL, ?, ?, 'Money Added', ?, ?, 'Successful', ?, ?, ?)
            """,
            (
                tx_ref,
                wallet["id"],
                amount_paise,
                category or "Top-Up",
                (description or "Wallet Top-Up").strip(),
                idempotency_key,
                is_suspicious,
                susp_reason,
            ),
        )
        tx_id = int(cursor.lastrowid)
        _push_undo_entry(conn, user_id, tx_id, f"Add Money ({tx_ref})", amount_paise)
        create_notification(
            conn,
            user_id=user_id,
            notif_type="success",
            title="Money Added to Wallet",
            message=f"{format_inr(amount_paise)} was added to your wallet ({tx_ref}).",
            tx_id=tx_id,
        )
        if is_suspicious:
            create_notification(
                conn,
                user_id=user_id,
                notif_type="security",
                title="High-Value Top-Up Flagged",
                message=susp_reason,
                tx_id=tx_id,
            )
        conn.commit()
    except sqlite3.Error as exc:
        conn.rollback()
        return {"success": False, "error": f"Database transaction failed: {exc}"}

    return {
        "success": True,
        "tx_id": tx_id,
        "tx_ref": tx_ref,
        "amount_paise": amount_paise,
        "transaction": get_transaction_by_id(conn, tx_id, wallet["id"]),
    }


def send_money(
    conn: sqlite3.Connection,
    sender_user_id: int,
    recipient_identifier: str,
    raw_amount: Any,
    category: str = "Transfer",
    description: str = "",
    idempotency_key: Optional[str] = None,
    as_pending: bool = False,
    priority: int = 3,
) -> dict[str, Any]:
    """Atomically transfer money from sender wallet to recipient wallet (or enqueue as pending)."""
    if not recipient_identifier or not recipient_identifier.strip():
        return {"success": False, "error": "Please enter a recipient username or wallet ID."}

    ok, amount_paise, err = parse_amount_to_paise(raw_amount)
    if not ok:
        return {"success": False, "error": err}

    if idempotency_key:
        dup = conn.execute(
            "SELECT id, tx_ref FROM transactions WHERE idempotency_key = ?",
            (idempotency_key,),
        ).fetchone()
        if dup:
            return {
                "success": False,
                "error": f"Duplicate transaction prevented (already processed as {dup['tx_ref']}).",
                "duplicate": True,
            }

    sender_wallet = get_wallet_by_user_id(conn, sender_user_id)
    if not sender_wallet:
        return {"success": False, "error": "Sender wallet not found."}
    if not sender_wallet["is_active"] or sender_wallet["status"] != "active":
        return {"success": False, "error": "Your wallet is frozen or account is suspended."}

    # Lookup recipient via our manual Hash Table
    recipient_info, hash_trace = lookup_recipient_via_hash_table(conn, recipient_identifier)
    if not recipient_info:
        _record_failed_attempt(
            conn,
            sender_wallet,
            None,
            amount_paise,
            "Money Sent",
            category,
            description or f"Transfer to {recipient_identifier}",
            "Recipient wallet or username does not exist",
        )
        return {
            "success": False,
            "error": f"Recipient '{recipient_identifier}' was not found.",
            "hash_trace": hash_trace,
        }

    recipient_wallet = get_wallet_by_id(conn, recipient_info["wallet_id"])
    if not recipient_wallet:
        return {"success": False, "error": "Recipient wallet unavailable."}

    if recipient_wallet["id"] == sender_wallet["id"]:
        return {"success": False, "error": "Self-transfers are not permitted."}

    if not recipient_wallet["is_active"] or recipient_wallet["status"] != "active":
        return {"success": False, "error": "Recipient account is currently suspended."}

    if sender_wallet["balance_paise"] < amount_paise:
        _record_failed_attempt(
            conn,
            sender_wallet,
            recipient_wallet["id"],
            amount_paise,
            "Money Sent",
            category,
            description or f"Transfer to {recipient_wallet['wallet_code']}",
            "Insufficient wallet balance",
        )
        return {
            "success": False,
            "error": f"Insufficient balance. Available: {format_inr(sender_wallet['balance_paise'])}.",
        }

    is_suspicious, susp_reason = _evaluate_suspicious_activity(
        conn, sender_wallet["id"], amount_paise
    )
    tx_ref = generate_tx_ref()
    clean_desc = (description or f"Transfer to {recipient_wallet['full_name']}").strip()

    # Queued / Pending Transfer mode (demonstrates FIFO Queue & Priority Queue)
    if as_pending:
        prio = max(1, min(10, int(priority)))
        try:
            conn.execute("BEGIN IMMEDIATE")
            cursor = conn.execute(
                """
                INSERT INTO transactions (
                    tx_ref, sender_wallet_id, receiver_wallet_id, amount_paise, tx_type,
                    category, description, status, idempotency_key, is_suspicious, suspicious_reason
                ) VALUES (?, ?, ?, ?, 'Money Sent', ?, ?, 'Pending', ?, ?, ?)
                """,
                (
                    tx_ref,
                    sender_wallet["id"],
                    recipient_wallet["id"],
                    amount_paise,
                    category or "Transfer",
                    clean_desc,
                    idempotency_key,
                    is_suspicious,
                    susp_reason,
                ),
            )
            tx_id = int(cursor.lastrowid)
            conn.execute(
                """
                INSERT INTO pending_transactions (
                    tx_id, sender_wallet_id, receiver_wallet_id, amount_paise, priority, category, description
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tx_id,
                    sender_wallet["id"],
                    recipient_wallet["id"],
                    amount_paise,
                    prio,
                    category or "Transfer",
                    clean_desc,
                ),
            )
            create_notification(
                conn,
                user_id=sender_user_id,
                notif_type="system",
                title="Transfer Queued (Pending)",
                message=(
                    f"{format_inr(amount_paise)} transfer to {recipient_wallet['full_name']} "
                    f"({tx_ref}) added to Pending Queue (Priority {prio})."
                ),
                tx_id=tx_id,
            )
            conn.commit()
        except sqlite3.Error as exc:
            conn.rollback()
            return {"success": False, "error": f"Failed to enqueue transfer: {exc}"}

        return {
            "success": True,
            "pending": True,
            "tx_id": tx_id,
            "tx_ref": tx_ref,
            "amount_paise": amount_paise,
            "hash_trace": hash_trace,
            "transaction": get_transaction_by_id(conn, tx_id, sender_wallet["id"]),
        }

    # Instant Atomic Transfer
    try:
        conn.execute("BEGIN IMMEDIATE")
        debit_res = conn.execute(
            """
            UPDATE wallets
            SET balance_paise = balance_paise - ?, updated_at = datetime('now', 'localtime')
            WHERE id = ? AND balance_paise >= ?
            """,
            (amount_paise, sender_wallet["id"], amount_paise),
        )
        if debit_res.rowcount != 1:
            conn.rollback()
            return {"success": False, "error": "Insufficient balance during atomic debit."}

        conn.execute(
            """
            UPDATE wallets
            SET balance_paise = balance_paise + ?, updated_at = datetime('now', 'localtime')
            WHERE id = ?
            """,
            (amount_paise, recipient_wallet["id"]),
        )
        cursor = conn.execute(
            """
            INSERT INTO transactions (
                tx_ref, sender_wallet_id, receiver_wallet_id, amount_paise, tx_type,
                category, description, status, idempotency_key, is_suspicious, suspicious_reason
            ) VALUES (?, ?, ?, ?, 'Money Sent', ?, ?, 'Successful', ?, ?, ?)
            """,
            (
                tx_ref,
                sender_wallet["id"],
                recipient_wallet["id"],
                amount_paise,
                category or "Transfer",
                clean_desc,
                idempotency_key,
                is_suspicious,
                susp_reason,
            ),
        )
        tx_id = int(cursor.lastrowid)
        _push_undo_entry(
            conn,
            sender_user_id,
            tx_id,
            f"Sent {format_inr(amount_paise)} to {recipient_wallet['username']} ({tx_ref})",
            amount_paise,
        )

        # Notifications for sender & recipient
        create_notification(
            conn,
            user_id=sender_user_id,
            notif_type="sent",
            title="Money Sent",
            message=(
                f"You sent {format_inr(amount_paise)} to {recipient_wallet['full_name']} "
                f"({recipient_wallet['wallet_code']}). Ref: {tx_ref}"
            ),
            tx_id=tx_id,
        )
        create_notification(
            conn,
            user_id=recipient_wallet["user_id"],
            notif_type="received",
            title="Money Received",
            message=(
                f"You received {format_inr(amount_paise)} from {sender_wallet['full_name']} "
                f"({sender_wallet['wallet_code']}). Ref: {tx_ref}"
            ),
            tx_id=tx_id,
        )
        if is_suspicious:
            create_notification(
                conn,
                user_id=sender_user_id,
                notif_type="security",
                title="Suspicious Large Transfer Alert",
                message=susp_reason,
                tx_id=tx_id,
            )

        new_balance = sender_wallet["balance_paise"] - amount_paise
        check_and_notify_low_balance(
            conn,
            sender_user_id,
            new_balance,
            sender_wallet["low_balance_threshold_paise"],
        )
        conn.commit()
    except sqlite3.Error as exc:
        conn.rollback()
        return {"success": False, "error": f"Transfer failed: {exc}"}

    return {
        "success": True,
        "pending": False,
        "tx_id": tx_id,
        "tx_ref": tx_ref,
        "amount_paise": amount_paise,
        "hash_trace": hash_trace,
        "transaction": get_transaction_by_id(conn, tx_id, sender_wallet["id"]),
    }


def withdraw_money(
    conn: sqlite3.Connection,
    user_id: int,
    raw_amount: Any,
    category: str = "Withdrawal",
    description: str = "Bank withdrawal from CashFlow wallet",
    idempotency_key: Optional[str] = None,
) -> dict[str, Any]:
    """Atomically withdraw money from a user's wallet."""
    ok, amount_paise, err = parse_amount_to_paise(raw_amount)
    if not ok:
        return {"success": False, "error": err}

    if idempotency_key:
        dup = conn.execute(
            "SELECT id, tx_ref FROM transactions WHERE idempotency_key = ?",
            (idempotency_key,),
        ).fetchone()
        if dup:
            return {
                "success": False,
                "error": f"Duplicate transaction prevented (already processed as {dup['tx_ref']}).",
                "duplicate": True,
            }

    wallet = get_wallet_by_user_id(conn, user_id)
    if not wallet:
        return {"success": False, "error": "Wallet not found."}
    if not wallet["is_active"] or wallet["status"] != "active":
        return {"success": False, "error": "Wallet is frozen or account is suspended."}

    if wallet["balance_paise"] < amount_paise:
        _record_failed_attempt(
            conn,
            wallet,
            None,
            amount_paise,
            "Money Withdrawn",
            category,
            description or "Bank withdrawal",
            "Insufficient wallet balance for withdrawal",
        )
        return {
            "success": False,
            "error": f"Insufficient balance. Available: {format_inr(wallet['balance_paise'])}.",
        }

    is_suspicious, susp_reason = _evaluate_suspicious_activity(conn, wallet["id"], amount_paise)
    tx_ref = generate_tx_ref()

    try:
        conn.execute("BEGIN IMMEDIATE")
        res = conn.execute(
            """
            UPDATE wallets
            SET balance_paise = balance_paise - ?, updated_at = datetime('now', 'localtime')
            WHERE id = ? AND balance_paise >= ?
            """,
            (amount_paise, wallet["id"], amount_paise),
        )
        if res.rowcount != 1:
            conn.rollback()
            return {"success": False, "error": "Insufficient balance during atomic withdrawal."}

        cursor = conn.execute(
            """
            INSERT INTO transactions (
                tx_ref, sender_wallet_id, receiver_wallet_id, amount_paise, tx_type,
                category, description, status, idempotency_key, is_suspicious, suspicious_reason
            ) VALUES (?, ?, NULL, ?, 'Money Withdrawn', ?, ?, 'Successful', ?, ?, ?)
            """,
            (
                tx_ref,
                wallet["id"],
                amount_paise,
                category or "Withdrawal",
                (description or "Bank Withdrawal").strip(),
                idempotency_key,
                is_suspicious,
                susp_reason,
            ),
        )
        tx_id = int(cursor.lastrowid)
        _push_undo_entry(conn, user_id, tx_id, f"Withdraw {format_inr(amount_paise)} ({tx_ref})", amount_paise)
        create_notification(
            conn,
            user_id=user_id,
            notif_type="success",
            title="Withdrawal Completed",
            message=f"{format_inr(amount_paise)} withdrawn to your linked bank account ({tx_ref}).",
            tx_id=tx_id,
        )
        new_balance = wallet["balance_paise"] - amount_paise
        check_and_notify_low_balance(
            conn, user_id, new_balance, wallet["low_balance_threshold_paise"]
        )
        conn.commit()
    except sqlite3.Error as exc:
        conn.rollback()
        return {"success": False, "error": f"Withdrawal failed: {exc}"}

    return {
        "success": True,
        "tx_id": tx_id,
        "tx_ref": tx_ref,
        "amount_paise": amount_paise,
        "transaction": get_transaction_by_id(conn, tx_id, wallet["id"]),
    }


def _fetch_pending_rows(conn: sqlite3.Connection, wallet_id: Optional[int] = None) -> list[dict[str, Any]]:
    sql = """
        SELECT pt.*, t.tx_ref, t.created_at,
               sw.wallet_code AS sender_wallet_code, su.username AS sender_username,
               sw.user_id AS sender_user_id,
               rw.wallet_code AS receiver_wallet_code, ru.username AS receiver_username,
               rw.user_id AS receiver_user_id
        FROM pending_transactions pt
        JOIN transactions t ON t.id = pt.tx_id
        LEFT JOIN wallets sw ON sw.id = pt.sender_wallet_id
        LEFT JOIN users su ON su.id = sw.user_id
        LEFT JOIN wallets rw ON rw.id = pt.receiver_wallet_id
        LEFT JOIN users ru ON ru.id = rw.user_id
        WHERE pt.status = 'Pending'
    """
    params: list[Any] = []
    if wallet_id is not None:
        sql += " AND (pt.sender_wallet_id = ? OR pt.receiver_wallet_id = ?)"
        params.extend([wallet_id, wallet_id])
    sql += " ORDER BY pt.enqueued_at ASC, pt.id ASC"
    rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def build_pending_queue(conn: sqlite3.Connection, wallet_id: Optional[int] = None) -> PendingTransactionQueue:
    """Populate our manual FIFO Queue with pending transactions from SQLite."""
    q = PendingTransactionQueue()
    for row in _fetch_pending_rows(conn, wallet_id):
        row["amount_formatted"] = format_inr(row["amount_paise"])
        q.enqueue(row)
    return q


def build_priority_queue(conn: sqlite3.Connection, wallet_id: Optional[int] = None) -> TransactionPriorityQueue:
    """Populate our manual Max-Heap Priority Queue with pending transactions from SQLite."""
    pq = TransactionPriorityQueue()
    for row in _fetch_pending_rows(conn, wallet_id):
        row["amount_formatted"] = format_inr(row["amount_paise"])
        pq.insert(row, priority=row["priority"])
    return pq


def _execute_pending_item(conn: sqlite3.Connection, item: dict[str, Any]) -> dict[str, Any]:
    """Execute a dequeued/extracted pending transfer atomically."""
    tx_id = item["tx_id"]
    sender_wallet_id = item["sender_wallet_id"]
    receiver_wallet_id = item["receiver_wallet_id"]
    amount_paise = item["amount_paise"]

    sender_wallet = get_wallet_by_id(conn, sender_wallet_id)
    receiver_wallet = get_wallet_by_id(conn, receiver_wallet_id)
    if not sender_wallet or not receiver_wallet:
        return {"success": False, "error": "Wallet missing for pending transaction."}

    try:
        conn.execute("BEGIN IMMEDIATE")
        debit = conn.execute(
            """
            UPDATE wallets
            SET balance_paise = balance_paise - ?, updated_at = datetime('now', 'localtime')
            WHERE id = ? AND balance_paise >= ?
            """,
            (amount_paise, sender_wallet_id, amount_paise),
        )
        if debit.rowcount != 1:
            conn.execute(
                "UPDATE transactions SET status = 'Failed', description = description || ' [Failed: Insufficient balance]' WHERE id = ?",
                (tx_id,),
            )
            conn.execute(
                "UPDATE pending_transactions SET status = 'Cancelled', processed_at = datetime('now', 'localtime') WHERE id = ?",
                (item["id"],),
            )
            create_notification(
                conn,
                user_id=sender_wallet["user_id"],
                notif_type="failed",
                title="Pending Transfer Failed",
                message=f"Pending transfer {item['tx_ref']} failed due to insufficient balance.",
                tx_id=tx_id,
            )
            conn.commit()
            return {"success": False, "error": f"Insufficient balance for {item['tx_ref']}; marked Failed."}

        conn.execute(
            """
            UPDATE wallets
            SET balance_paise = balance_paise + ?, updated_at = datetime('now', 'localtime')
            WHERE id = ?
            """,
            (amount_paise, receiver_wallet_id),
        )
        conn.execute("UPDATE transactions SET status = 'Successful' WHERE id = ?", (tx_id,))
        conn.execute(
            "UPDATE pending_transactions SET status = 'Processed', processed_at = datetime('now', 'localtime') WHERE id = ?",
            (item["id"],),
        )
        _push_undo_entry(
            conn,
            sender_wallet["user_id"],
            tx_id,
            f"Processed {format_inr(amount_paise)} ({item['tx_ref']})",
            amount_paise,
        )
        create_notification(
            conn,
            user_id=sender_wallet["user_id"],
            notif_type="sent",
            title="Pending Transfer Processed",
            message=f"Queued transfer {item['tx_ref']} ({format_inr(amount_paise)}) completed.",
            tx_id=tx_id,
        )
        create_notification(
            conn,
            user_id=receiver_wallet["user_id"],
            notif_type="received",
            title="Money Received",
            message=f"You received {format_inr(amount_paise)} from {sender_wallet['full_name']} ({item['tx_ref']}).",
            tx_id=tx_id,
        )
        new_balance = sender_wallet["balance_paise"] - amount_paise
        check_and_notify_low_balance(
            conn, sender_wallet["user_id"], new_balance, sender_wallet["low_balance_threshold_paise"]
        )
        conn.commit()
        return {"success": True, "tx_ref": item["tx_ref"], "tx_id": tx_id}
    except sqlite3.Error as exc:
        conn.rollback()
        return {"success": False, "error": f"Execution failed: {exc}"}


def process_next_pending_fifo(
    conn: sqlite3.Connection, wallet_id: Optional[int] = None
) -> dict[str, Any]:
    """Process the front pending transaction using our manual FIFO Queue."""
    q = build_pending_queue(conn, wallet_id)
    deq = q.dequeue()
    if not deq["dequeued"] or deq["data"] is None:
        return {"success": False, "error": "Pending FIFO queue is empty.", "ds_steps": deq["steps"]}
    res = _execute_pending_item(conn, deq["data"])
    res["ds_steps"] = deq["steps"]
    res["queue_state"] = q.display()
    return res


def process_highest_priority_pending(
    conn: sqlite3.Connection, wallet_id: Optional[int] = None
) -> dict[str, Any]:
    """Process the highest-priority pending transaction using our manual Max-Heap Priority Queue."""
    pq = build_priority_queue(conn, wallet_id)
    ext = pq.extract_max()
    if not ext["extracted"] or ext["data"] is None:
        return {"success": False, "error": "Priority queue is empty.", "ds_steps": ext["steps"]}
    res = _execute_pending_item(conn, ext["data"])
    res["ds_steps"] = ext["steps"]
    res["priority"] = ext["priority"]
    res["pq_state"] = pq.display()
    return res


def build_undo_stack(conn: sqlite3.Connection, user_id: int) -> UndoOperationStack:
    """Populate our manual LIFO UndoOperationStack from user's reversible entries."""
    stack = UndoOperationStack(max_capacity=Config.MAX_UNDO_STACK_SIZE)
    rows = conn.execute(
        """
        SELECT u.*, t.tx_ref, t.tx_type, t.status AS tx_status,
               t.sender_wallet_id, t.receiver_wallet_id
        FROM undo_stack_entries u
        JOIN transactions t ON t.id = u.tx_id
        WHERE u.user_id = ? AND u.is_undone = 0 AND t.status = 'Successful'
        ORDER BY u.id ASC
        """,
        (user_id,),
    ).fetchall()
    for row in rows:
        item = dict(row)
        item["amount_formatted"] = format_inr(item["amount_paise"])
        stack.push(item)
    return stack


def undo_latest_operation(conn: sqlite3.Connection, user_id: int) -> dict[str, Any]:
    """Pop the latest reversible operation from UndoOperationStack and record a compensating transaction."""
    stack = build_undo_stack(conn, user_id)

    def _is_eligible(op: dict[str, Any]) -> tuple[bool, str]:
        if op.get("tx_status") != "Successful":
            return False, "Only successful transactions can be reversed."
        existing_rev = conn.execute(
            "SELECT id FROM transactions WHERE reversed_tx_id = ?",
            (op["tx_id"],),
        ).fetchone()
        if existing_rev:
            return False, "This transaction has already been reversed."
        return True, ""

    popped = stack.pop_eligible(_is_eligible)
    if not popped["popped"] or popped["data"] is None:
        return {
            "success": False,
            "error": popped.get("reason", "No reversible operations on stack."),
            "ds_steps": popped.get("steps", []),
        }

    op = popped["data"]
    orig_tx_id = op["tx_id"]
    orig_ref = op["tx_ref"]
    amount_paise = op["amount_paise"]
    tx_type = op["tx_type"]
    sender_wid = op["sender_wallet_id"]
    receiver_wid = op["receiver_wallet_id"]
    rev_ref = generate_tx_ref()

    try:
        conn.execute("BEGIN IMMEDIATE")
        if tx_type == "Money Sent" and sender_wid and receiver_wid:
            # Compensate transfer: receiver returns funds to sender
            debit = conn.execute(
                """
                UPDATE wallets
                SET balance_paise = balance_paise - ?, updated_at = datetime('now', 'localtime')
                WHERE id = ? AND balance_paise >= ?
                """,
                (amount_paise, receiver_wid, amount_paise),
            )
            if debit.rowcount != 1:
                conn.rollback()
                return {
                    "success": False,
                    "error": "Cannot reverse transfer: recipient has insufficient funds for reversal.",
                }
            conn.execute(
                """
                UPDATE wallets
                SET balance_paise = balance_paise + ?, updated_at = datetime('now', 'localtime')
                WHERE id = ?
                """,
                (amount_paise, sender_wid),
            )
            cur = conn.execute(
                """
                INSERT INTO transactions (
                    tx_ref, sender_wallet_id, receiver_wallet_id, amount_paise, tx_type,
                    category, description, status, reversed_tx_id
                ) VALUES (?, ?, ?, ?, 'Money Sent', 'Reversal', ?, 'Successful', ?)
                """,
                (
                    rev_ref,
                    receiver_wid,
                    sender_wid,
                    amount_paise,
                    f"Undo Reversal of {orig_ref}",
                    orig_tx_id,
                ),
            )
            rev_tx_id = int(cur.lastrowid)
        elif tx_type == "Money Added" and receiver_wid:
            # Compensate top-up via compensating withdrawal
            debit = conn.execute(
                """
                UPDATE wallets
                SET balance_paise = balance_paise - ?, updated_at = datetime('now', 'localtime')
                WHERE id = ? AND balance_paise >= ?
                """,
                (amount_paise, receiver_wid, amount_paise),
            )
            if debit.rowcount != 1:
                conn.rollback()
                return {
                    "success": False,
                    "error": "Cannot undo top-up: insufficient remaining balance.",
                }
            cur = conn.execute(
                """
                INSERT INTO transactions (
                    tx_ref, sender_wallet_id, receiver_wallet_id, amount_paise, tx_type,
                    category, description, status, reversed_tx_id
                ) VALUES (?, ?, NULL, ?, 'Money Withdrawn', 'Reversal', ?, 'Successful', ?)
                """,
                (rev_ref, receiver_wid, amount_paise, f"Undo Reversal of {orig_ref}", orig_tx_id),
            )
            rev_tx_id = int(cur.lastrowid)
        elif tx_type == "Money Withdrawn" and sender_wid:
            # Compensate withdrawal via compensating credit
            conn.execute(
                """
                UPDATE wallets
                SET balance_paise = balance_paise + ?, updated_at = datetime('now', 'localtime')
                WHERE id = ?
                """,
                (amount_paise, sender_wid),
            )
            cur = conn.execute(
                """
                INSERT INTO transactions (
                    tx_ref, sender_wallet_id, receiver_wallet_id, amount_paise, tx_type,
                    category, description, status, reversed_tx_id
                ) VALUES (?, NULL, ?, ?, 'Money Added', 'Reversal', ?, 'Successful', ?)
                """,
                (rev_ref, sender_wid, amount_paise, f"Undo Reversal of {orig_ref}", orig_tx_id),
            )
            rev_tx_id = int(cur.lastrowid)
        else:
            conn.rollback()
            return {"success": False, "error": "Unsupported transaction type for undo."}

        conn.execute(
            """
            UPDATE undo_stack_entries
            SET is_undone = 1, reversal_tx_id = ?, undone_at = datetime('now', 'localtime')
            WHERE id = ?
            """,
            (rev_tx_id, op["id"]),
        )
        create_notification(
            conn,
            user_id=user_id,
            notif_type="system",
            title="Operation Reversed (Undo Stack)",
            message=f"Recorded compensating transaction {rev_ref} to reverse {orig_ref} ({format_inr(amount_paise)}).",
            tx_id=rev_tx_id,
        )
        conn.commit()
    except sqlite3.Error as exc:
        conn.rollback()
        return {"success": False, "error": f"Undo failed: {exc}"}

    return {
        "success": True,
        "reversed_tx_ref": orig_ref,
        "compensating_tx_ref": rev_ref,
        "compensating_tx_id": rev_tx_id,
        "amount_paise": amount_paise,
        "ds_steps": popped["steps"],
        "stack_state": stack.display(),
    }
