"""Shared authentication decorators and request context helpers."""

from __future__ import annotations
from functools import wraps
from typing import Any, Callable, Optional

from flask import flash, g, redirect, session, url_for

from database.db import get_db
from models.user import get_user_by_id
from models.wallet import format_inr
from services.notification_service import get_unread_count


def get_current_user() -> Optional[dict[str, Any]]:
    """Load the logged-in user and wallet from SQLite once per request."""
    if hasattr(g, "current_user"):
        return g.current_user
    user_id = session.get("user_id")
    if not user_id:
        g.current_user = None
        return None
    conn = get_db()
    user = get_user_by_id(conn, int(user_id))
    if not user or not user["is_active"]:
        session.clear()
        g.current_user = None
        return None
    user["balance_formatted"] = format_inr(user.get("balance_paise", 0))
    user["unread_notifications"] = get_unread_count(conn, user["id"])
    g.current_user = user
    return user


def login_required(view: Callable) -> Callable:
    """Require an authenticated active user session."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if get_current_user() is None:
            flash("Please sign in to access CashFlow.", "warning")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view: Callable) -> Callable:
    """Require an authenticated administrator session."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = get_current_user()
        if user is None:
            flash("Please sign in as an administrator.", "warning")
            return redirect(url_for("auth.login"))
        if user.get("role") != "admin":
            flash("Administrator privileges are required to view that page.", "danger")
            return redirect(url_for("wallet.dashboard"))
        return view(*args, **kwargs)
    return wrapped
