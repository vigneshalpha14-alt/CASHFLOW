"""Notification management service for CashFlow alerts and activity feeds."""

from __future__ import annotations
import sqlite3
from typing import Any, Optional

from models.wallet import format_inr


def create_notification(
    conn: sqlite3.Connection,
    user_id: int,
    notif_type: str,
    title: str,
    message: str,
    tx_id: Optional[int] = None,
) -> int:
    cursor = conn.execute(
        """
        INSERT INTO notifications (user_id, tx_id, notif_type, title, message)
        VALUES (?, ?, ?, ?, ?)
        """,
        (user_id, tx_id, notif_type, title, message),
    )
    return int(cursor.lastrowid)


def check_and_notify_low_balance(
    conn: sqlite3.Connection, user_id: int, balance_paise: int, threshold_paise: int
) -> bool:
    """Emit a low balance alert if wallet balance falls below configured threshold."""
    if balance_paise < threshold_paise:
        create_notification(
            conn,
            user_id=user_id,
            notif_type="low_balance",
            title="Low Balance Alert",
            message=(
                f"Your CashFlow wallet balance ({format_inr(balance_paise)}) has fallen below "
                f"your alert threshold of {format_inr(threshold_paise)}."
            ),
        )
        return True
    return False


def get_user_notifications(
    conn: sqlite3.Connection, user_id: int, limit: int = 50, unread_only: bool = False
) -> list[dict[str, Any]]:
    sql = """
        SELECT n.*, t.tx_ref
        FROM notifications n
        LEFT JOIN transactions t ON t.id = n.tx_id
        WHERE n.user_id = ?
    """
    if unread_only:
        sql += " AND n.is_read = 0"
    sql += " ORDER BY n.created_at DESC, n.id DESC LIMIT ?"
    rows = conn.execute(sql, (user_id, limit)).fetchall()
    return [dict(r) for r in rows]


def get_unread_count(conn: sqlite3.Connection, user_id: int) -> int:
    row = conn.execute(
        "SELECT COUNT(*) AS cnt FROM notifications WHERE user_id = ? AND is_read = 0",
        (user_id,),
    ).fetchone()
    return int(row["cnt"]) if row else 0


def mark_notification_read(conn: sqlite3.Connection, notification_id: int, user_id: int) -> None:
    conn.execute(
        "UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?",
        (notification_id, user_id),
    )


def mark_all_read(conn: sqlite3.Connection, user_id: int) -> None:
    conn.execute(
        "UPDATE notifications SET is_read = 1 WHERE user_id = ? AND is_read = 0",
        (user_id,),
    )
