"""User model helpers for CashFlow authentication and account management."""

from __future__ import annotations
import sqlite3
from typing import Any, Optional
from werkzeug.security import check_password_hash, generate_password_hash


def create_user(
    conn: sqlite3.Connection,
    username: str,
    email: str,
    password: str,
    full_name: str,
    phone: str = "",
    role: str = "user",
    low_balance_threshold_paise: int = 50000,
) -> int:
    """Create a new user with a securely hashed password and return user_id."""
    password_hash = generate_password_hash(password)
    cursor = conn.execute(
        """
        INSERT INTO users (
            username, email, password_hash, full_name, phone, role, low_balance_threshold_paise
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            username.strip().lower(),
            email.strip().lower(),
            password_hash,
            full_name.strip(),
            phone.strip(),
            role,
            low_balance_threshold_paise,
        ),
    )
    user_id = cursor.lastrowid
    if role == "admin":
        conn.execute(
            """
            INSERT OR IGNORE INTO admin (user_id, admin_level, department)
            VALUES (?, 'superadmin', 'Platform Operations')
            """,
            (user_id,),
        )
    return int(user_id)


def verify_user_password(user_row: sqlite3.Row | dict[str, Any], password: str) -> bool:
    """Verify plaintext password against stored Werkzeug password hash."""
    return check_password_hash(user_row["password_hash"], password)


def get_user_by_id(conn: sqlite3.Connection, user_id: int) -> Optional[dict[str, Any]]:
    row = conn.execute(
        """
        SELECT u.*, w.id AS wallet_id, w.wallet_code, w.balance_paise, w.status AS wallet_status
        FROM users u
        LEFT JOIN wallets w ON w.user_id = u.id
        WHERE u.id = ?
        """,
        (user_id,),
    ).fetchone()
    return dict(row) if row else None


def get_user_by_username(conn: sqlite3.Connection, username: str) -> Optional[dict[str, Any]]:
    row = conn.execute(
        "SELECT * FROM users WHERE LOWER(username) = LOWER(?)",
        (username.strip(),),
    ).fetchone()
    return dict(row) if row else None


def get_user_by_email(conn: sqlite3.Connection, email: str) -> Optional[dict[str, Any]]:
    row = conn.execute(
        "SELECT * FROM users WHERE LOWER(email) = LOWER(?)",
        (email.strip(),),
    ).fetchone()
    return dict(row) if row else None


def get_user_by_login(conn: sqlite3.Connection, identifier: str) -> Optional[dict[str, Any]]:
    """Lookup user by username or email."""
    ident = identifier.strip().lower()
    row = conn.execute(
        "SELECT * FROM users WHERE LOWER(username) = ? OR LOWER(email) = ?",
        (ident, ident),
    ).fetchone()
    return dict(row) if row else None


def update_user_profile(
    conn: sqlite3.Connection,
    user_id: int,
    full_name: str,
    email: str,
    phone: str,
    low_balance_threshold_paise: int,
) -> None:
    conn.execute(
        """
        UPDATE users
        SET full_name = ?, email = ?, phone = ?, low_balance_threshold_paise = ?,
            updated_at = datetime('now', 'localtime')
        WHERE id = ?
        """,
        (
            full_name.strip(),
            email.strip().lower(),
            phone.strip(),
            max(0, int(low_balance_threshold_paise)),
            user_id,
        ),
    )


def update_user_password(conn: sqlite3.Connection, user_id: int, new_password: str) -> None:
    conn.execute(
        """
        UPDATE users
        SET password_hash = ?, updated_at = datetime('now', 'localtime')
        WHERE id = ?
        """,
        (generate_password_hash(new_password), user_id),
    )


def set_user_active_status(conn: sqlite3.Connection, user_id: int, is_active: bool) -> None:
    flag = 1 if is_active else 0
    wallet_status = "active" if is_active else "frozen"
    conn.execute(
        "UPDATE users SET is_active = ?, updated_at = datetime('now', 'localtime') WHERE id = ?",
        (flag, user_id),
    )
    conn.execute(
        "UPDATE wallets SET status = ?, updated_at = datetime('now', 'localtime') WHERE user_id = ?",
        (wallet_status, user_id),
    )


def list_all_users_with_wallets(
    conn: sqlite3.Connection, search: str = ""
) -> list[dict[str, Any]]:
    query = """
        SELECT u.id, u.username, u.email, u.full_name, u.phone, u.role,
               u.is_active, u.low_balance_threshold_paise, u.created_at,
               w.id AS wallet_id, w.wallet_code, w.balance_paise, w.status AS wallet_status
        FROM users u
        LEFT JOIN wallets w ON w.user_id = u.id
    """
    params: list[Any] = []
    if search.strip():
        like = f"%{search.strip()}%"
        query += """
            WHERE u.username LIKE ? OR u.email LIKE ? OR u.full_name LIKE ? OR w.wallet_code LIKE ?
        """
        params.extend([like, like, like, like])
    query += " ORDER BY u.id ASC"
    rows = conn.execute(query, params).fetchall()
    return [dict(r) for r in rows]
