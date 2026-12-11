"""Transaction model helpers and perspective normalization for CashFlow."""

from __future__ import annotations
import secrets
import sqlite3
from datetime import datetime
from typing import Any, Optional

from models.wallet import format_inr


def generate_tx_ref() -> str:
    """Generate a unique human-readable transaction ID (e.g. TXN20261211A1B2C3)."""
    stamp = datetime.now().strftime("%Y%m%d%H%M%S")
    rand = secrets.token_hex(3).upper()
    return f"TXN{stamp}{rand}"


BASE_TX_SELECT = """
    SELECT t.*,
           sw.wallet_code AS sender_wallet_code,
           su.username AS sender_username,
           su.full_name AS sender_name,
           rw.wallet_code AS receiver_wallet_code,
           ru.username AS receiver_username,
           ru.full_name AS receiver_name
    FROM transactions t
    LEFT JOIN wallets sw ON sw.id = t.sender_wallet_id
    LEFT JOIN users su ON su.id = sw.user_id
    LEFT JOIN wallets rw ON rw.id = t.receiver_wallet_id
    LEFT JOIN users ru ON ru.id = rw.user_id
"""


def normalize_tx_for_viewer(
    row: sqlite3.Row | dict[str, Any], viewer_wallet_id: Optional[int] = None
) -> dict[str, Any]:
    """Convert a DB transaction row to a rich dictionary with perspective tx_type."""
    tx = dict(row)
    tx["amount_inr"] = round(tx["amount_paise"] / 100, 2)
    tx["amount_formatted"] = format_inr(tx["amount_paise"])

    # Determine perspective transaction type for a specific wallet
    display_type = tx["tx_type"]
    direction = "neutral"
    if viewer_wallet_id is not None:
        if tx["tx_type"] == "Money Added" and tx["receiver_wallet_id"] == viewer_wallet_id:
            display_type = "Money Added"
            direction = "credit"
        elif tx["tx_type"] == "Money Withdrawn" and tx["sender_wallet_id"] == viewer_wallet_id:
            display_type = "Money Withdrawn"
            direction = "debit"
        elif tx["sender_wallet_id"] == viewer_wallet_id and tx["receiver_wallet_id"] is not None:
            display_type = "Money Sent"
            direction = "debit"
        elif tx["receiver_wallet_id"] == viewer_wallet_id and tx["sender_wallet_id"] is not None:
            display_type = "Money Received"
            direction = "credit"
    else:
        if tx["tx_type"] in ("Money Added", "Money Received"):
            direction = "credit"
        else:
            direction = "debit"

    tx["display_type"] = display_type
    tx["direction"] = direction
    tx["sender_label"] = (
        f"{tx['sender_name']} ({tx['sender_wallet_code']})"
        if tx.get("sender_wallet_code")
        else "External Bank / Card"
    )
    tx["receiver_label"] = (
        f"{tx['receiver_name']} ({tx['receiver_wallet_code']})"
        if tx.get("receiver_wallet_code")
        else "Linked Bank Account"
    )
    return tx


def get_transaction_by_ref(
    conn: sqlite3.Connection, tx_ref: str, viewer_wallet_id: Optional[int] = None
) -> Optional[dict[str, Any]]:
    row = conn.execute(BASE_TX_SELECT + " WHERE UPPER(t.tx_ref) = UPPER(?)", (tx_ref.strip(),)).fetchone()
    return normalize_tx_for_viewer(row, viewer_wallet_id) if row else None


def get_transaction_by_id(
    conn: sqlite3.Connection, tx_id: int, viewer_wallet_id: Optional[int] = None
) -> Optional[dict[str, Any]]:
    row = conn.execute(BASE_TX_SELECT + " WHERE t.id = ?", (tx_id,)).fetchone()
    return normalize_tx_for_viewer(row, viewer_wallet_id) if row else None


def get_transactions_for_wallet(
    conn: sqlite3.Connection, wallet_id: int, limit: Optional[int] = None
) -> list[dict[str, Any]]:
    sql = BASE_TX_SELECT + """
        WHERE t.sender_wallet_id = ? OR t.receiver_wallet_id = ?
        ORDER BY t.created_at DESC, t.id DESC
    """
    params: list[Any] = [wallet_id, wallet_id]
    if limit is not None:
        sql += " LIMIT ?"
        params.append(int(limit))
    rows = conn.execute(sql, params).fetchall()
    return [normalize_tx_for_viewer(r, wallet_id) for r in rows]


def get_all_transactions(
    conn: sqlite3.Connection, limit: Optional[int] = None
) -> list[dict[str, Any]]:
    sql = BASE_TX_SELECT + " ORDER BY t.created_at DESC, t.id DESC"
    params: list[Any] = []
    if limit is not None:
        sql += " LIMIT ?"
        params.append(int(limit))
    rows = conn.execute(sql, params).fetchall()
    return [normalize_tx_for_viewer(r, None) for r in rows]
