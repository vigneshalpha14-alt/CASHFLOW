"""Wallet model helpers and Hash Table indexing for CashFlow."""

from __future__ import annotations
import sqlite3
from decimal import Decimal, InvalidOperation
from typing import Any, Optional

from data_structures.hash_table import WalletHashTable


def format_inr(paise: int | None) -> str:
    """Format integer paise cleanly as INR currency string."""
    val = int(paise or 0)
    sign = "-" if val < 0 else ""
    abs_val = abs(val)
    rupees = abs_val // 100
    rem = abs_val % 100
    return f"{sign}₹{rupees:,}.{rem:02d}"


def parse_amount_to_paise(raw_amount: Any) -> tuple[bool, int, str]:
    """Validate and convert an input rupee amount string/number into integer paise."""
    if raw_amount is None or str(raw_amount).strip() == "":
        return False, 0, "Please enter an amount."
    try:
        dec = Decimal(str(raw_amount).strip())
    except (InvalidOperation, ValueError):
        return False, 0, "Invalid numeric amount format."

    if dec <= 0:
        return False, 0, "Amount must be greater than ₹0.00."

    # Reject more than 2 decimal places
    if dec.as_tuple().exponent < -2:
        return False, 0, "Amount cannot have more than 2 decimal places."

    paise = int((dec * 100).to_integral_value())
    if paise < 100:
        return False, 0, "Minimum transaction amount is ₹1.00."
    if paise > 10_000_000:
        return False, 0, "Maximum single transaction limit is ₹1,00,000.00."
    return True, paise, ""


def generate_wallet_code(user_id: int) -> str:
    """Generate deterministic unique CashFlow wallet ID (e.g., CFW100001)."""
    return f"CFW{100000 + int(user_id)}"


def create_wallet_for_user(
    conn: sqlite3.Connection, user_id: int, initial_balance_paise: int = 0
) -> dict[str, Any]:
    """Create a wallet record for a newly registered user."""
    wallet_code = generate_wallet_code(user_id)
    cursor = conn.execute(
        """
        INSERT INTO wallets (user_id, wallet_code, balance_paise, currency, status)
        VALUES (?, ?, ?, 'INR', 'active')
        """,
        (user_id, wallet_code, max(0, int(initial_balance_paise))),
    )
    return {
        "id": int(cursor.lastrowid),
        "user_id": user_id,
        "wallet_code": wallet_code,
        "balance_paise": max(0, int(initial_balance_paise)),
    }


def get_wallet_by_id(conn: sqlite3.Connection, wallet_id: int) -> Optional[dict[str, Any]]:
    row = conn.execute(
        """
        SELECT w.*, u.username, u.full_name, u.email, u.is_active, u.low_balance_threshold_paise
        FROM wallets w
        JOIN users u ON u.id = w.user_id
        WHERE w.id = ?
        """,
        (wallet_id,),
    ).fetchone()
    return dict(row) if row else None


def get_wallet_by_user_id(conn: sqlite3.Connection, user_id: int) -> Optional[dict[str, Any]]:
    row = conn.execute(
        """
        SELECT w.*, u.username, u.full_name, u.email, u.is_active, u.low_balance_threshold_paise
        FROM wallets w
        JOIN users u ON u.id = w.user_id
        WHERE w.user_id = ?
        """,
        (user_id,),
    ).fetchone()
    return dict(row) if row else None


def get_wallet_by_code(conn: sqlite3.Connection, wallet_code: str) -> Optional[dict[str, Any]]:
    row = conn.execute(
        """
        SELECT w.*, u.username, u.full_name, u.email, u.is_active, u.low_balance_threshold_paise
        FROM wallets w
        JOIN users u ON u.id = w.user_id
        WHERE UPPER(w.wallet_code) = UPPER(?)
        """,
        (wallet_code.strip(),),
    ).fetchone()
    return dict(row) if row else None


def build_wallet_hash_table(conn: sqlite3.Connection, capacity: int = 17) -> WalletHashTable:
    """Populate our manual WalletHashTable with all wallet_codes and usernames for O(1) lookup."""
    ht = WalletHashTable(capacity=capacity, auto_rehash=False)
    rows = conn.execute(
        """
        SELECT w.id AS wallet_id, w.wallet_code, w.balance_paise, w.status AS wallet_status,
               u.id AS user_id, u.username, u.full_name, u.email, u.is_active
        FROM wallets w
        JOIN users u ON u.id = w.user_id
        ORDER BY w.id ASC
        """
    ).fetchall()
    for row in rows:
        payload = dict(row)
        ht.insert(payload["wallet_code"], payload)
        ht.insert(payload["username"], payload)
    return ht


def lookup_recipient_via_hash_table(
    conn: sqlite3.Connection, identifier: str
) -> tuple[Optional[dict[str, Any]], dict[str, Any]]:
    """Lookup a recipient by wallet_code or username using WalletHashTable."""
    ht = build_wallet_hash_table(conn)
    res = ht.search(identifier.strip())
    if res["found"] and res["value"]:
        return res["value"], res
    return None, res
