"""Dashboard, Wallet Management, Quick Actions, Notifications, Queue & Undo routes."""

from __future__ import annotations
import secrets
from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for

from database.db import get_db
from models.transaction import get_transactions_for_wallet
from models.wallet import build_wallet_hash_table, format_inr, lookup_recipient_via_hash_table
from routes import get_current_user, login_required
from services.notification_service import (
    get_user_notifications,
    mark_all_read,
    mark_notification_read,
)
from services.transaction_service import get_analytics_data, get_wallet_dashboard_stats
from services.wallet_service import (
    add_money,
    build_pending_queue,
    build_priority_queue,
    build_undo_stack,
    process_highest_priority_pending,
    process_next_pending_fifo,
    send_money,
    undo_latest_operation,
    withdraw_money,
)

wallet_bp = Blueprint("wallet", __name__)


@wallet_bp.route("/dashboard")
@login_required
def dashboard():
    """Main Dashboard displaying dynamic wallet stats, charts, recent txs, and notifications."""
    user = get_current_user()
    assert user is not None
    conn = get_db()
    wallet_id = user["wallet_id"]

    stats = get_wallet_dashboard_stats(conn, wallet_id)
    recent_txs = get_transactions_for_wallet(conn, wallet_id, limit=6)
    notifications = get_user_notifications(conn, user["id"], limit=6)
    analytics = get_analytics_data(conn, wallet_id)
    pending_queue = build_pending_queue(conn, wallet_id).display()
    undo_stack = build_undo_stack(conn, user["id"]).display()
    low_balance_warning = user["balance_paise"] < user["low_balance_threshold_paise"]

    return render_template(
        "dashboard.html",
        user=user,
        stats=stats,
        recent_txs=recent_txs,
        notifications=notifications,
        analytics=analytics,
        pending_queue=pending_queue,
        undo_stack=undo_stack,
        low_balance_warning=low_balance_warning,
        threshold_formatted=format_inr(user["low_balance_threshold_paise"]),
    )


@wallet_bp.route("/wallet")
@login_required
def my_wallet():
    """My Wallet page showing wallet details, Undo Stack, Pending Queue, and Priority Queue."""
    user = get_current_user()
    assert user is not None
    conn = get_db()
    wallet_id = user["wallet_id"]

    stats = get_wallet_dashboard_stats(conn, wallet_id)
    undo_stack = build_undo_stack(conn, user["id"]).display()
    pending_queue = build_pending_queue(conn, wallet_id).display()
    priority_queue = build_priority_queue(conn, wallet_id).display()
    hash_table = build_wallet_hash_table(conn).display()

    return render_template(
        "wallet.html",
        user=user,
        stats=stats,
        undo_stack=undo_stack,
        pending_queue=pending_queue,
        priority_queue=priority_queue,
        hash_table=hash_table,
    )


@wallet_bp.route("/wallet/add", methods=["GET", "POST"])
@login_required
def add_money_view():
    """Add Money page."""
    user = get_current_user()
    assert user is not None
    conn = get_db()

    if request.method == "POST":
        amount = request.form.get("amount")
        category = request.form.get("category", "Top-Up")
        description = request.form.get("description", "Wallet Top-Up")
        idem_key = request.form.get("idempotency_key") or None

        res = add_money(conn, user["id"], amount, category, description, idem_key)
        if res["success"]:
            flash(
                f"Added {format_inr(res['amount_paise'])} to your wallet! Ref: {res['tx_ref']}",
                "success",
            )
            return redirect(url_for("transactions.detail", tx_ref=res["tx_ref"]))
        flash(res["error"], "danger")

    return render_template(
        "add_money.html",
        user=user,
        idempotency_key=f"ADD-{secrets.token_hex(8)}",
    )


@wallet_bp.route("/wallet/send", methods=["GET", "POST"])
@login_required
def send_money_view():
    """Send Money page with instant transfer or queued pending priority transfer."""
    user = get_current_user()
    assert user is not None
    conn = get_db()

    if request.method == "POST":
        recipient = (request.form.get("recipient") or "").strip()
        amount = request.form.get("amount")
        category = request.form.get("category", "Transfer")
        description = request.form.get("description", "")
        idem_key = request.form.get("idempotency_key") or None
        mode = request.form.get("transfer_mode", "instant")
        priority = int(request.form.get("priority", 5) or 5)

        res = send_money(
            conn,
            sender_user_id=user["id"],
            recipient_identifier=recipient,
            raw_amount=amount,
            category=category,
            description=description,
            idempotency_key=idem_key,
            as_pending=(mode == "queued"),
            priority=priority,
        )
        if res["success"]:
            if res.get("pending"):
                flash(
                    f"Transfer queued ({res['tx_ref']}) in Pending Queue with Priority {priority}.",
                    "info",
                )
                return redirect(url_for("wallet.my_wallet"))
            flash(
                f"Sent {format_inr(res['amount_paise'])} successfully! Ref: {res['tx_ref']}",
                "success",
            )
            return redirect(url_for("transactions.detail", tx_ref=res["tx_ref"]))
        flash(res["error"], "danger")

    # Provide quick contact suggestions (excluding self)
    contacts = conn.execute(
        """
        SELECT u.username, u.full_name, w.wallet_code
        FROM users u
        JOIN wallets w ON w.user_id = u.id
        WHERE u.id != ? AND u.is_active = 1 AND u.role = 'user'
        ORDER BY u.full_name ASC LIMIT 8
        """,
        (user["id"],),
    ).fetchall()

    return render_template(
        "send_money.html",
        user=user,
        contacts=[dict(c) for c in contacts],
        idempotency_key=f"SEND-{secrets.token_hex(8)}",
        prefill_recipient=request.args.get("recipient", ""),
    )


@wallet_bp.route("/api/wallet/lookup")
@login_required
def api_lookup_recipient():
    """Lookup recipient by wallet ID or username using manual WalletHashTable."""
    query = (request.args.get("q") or "").strip()
    if not query:
        return jsonify({"found": False, "message": "Enter a wallet ID or username."})

    conn = get_db()
    recipient, trace = lookup_recipient_via_hash_table(conn, query)
    if not recipient:
        return jsonify(
            {
                "found": False,
                "message": "No active wallet matched.",
                "hash_trace": trace,
            }
        )
    return jsonify(
        {
            "found": True,
            "recipient": {
                "username": recipient["username"],
                "full_name": recipient["full_name"],
                "wallet_code": recipient["wallet_code"],
                "is_active": bool(recipient["is_active"]),
            },
            "hash_trace": trace,
        }
    )


@wallet_bp.route("/wallet/withdraw", methods=["GET", "POST"])
@login_required
def withdraw_money_view():
    """Withdraw Money page."""
    user = get_current_user()
    assert user is not None
    conn = get_db()

    if request.method == "POST":
        amount = request.form.get("amount")
        category = request.form.get("category", "Withdrawal")
        description = request.form.get("description", "Bank Withdrawal")
        idem_key = request.form.get("idempotency_key") or None

        res = withdraw_money(conn, user["id"], amount, category, description, idem_key)
        if res["success"]:
            flash(
                f"Withdrew {format_inr(res['amount_paise'])} successfully! Ref: {res['tx_ref']}",
                "success",
            )
            return redirect(url_for("transactions.detail", tx_ref=res["tx_ref"]))
        flash(res["error"], "danger")

    return render_template(
        "withdraw.html",
        user=user,
        idempotency_key=f"WD-{secrets.token_hex(8)}",
    )


@wallet_bp.route("/wallet/undo", methods=["POST"])
@login_required
def undo_operation():
    """Undo latest eligible transaction using UndoOperationStack (creates compensating tx)."""
    user = get_current_user()
    assert user is not None
    conn = get_db()
    res = undo_latest_operation(conn, user["id"])
    if res["success"]:
        flash(
            f"Undo Stack executed: {res['reversed_tx_ref']} reversed via compensating tx {res['compensating_tx_ref']}.",
            "success",
        )
    else:
        flash(res["error"], "warning")
    return redirect(request.referrer or url_for("wallet.my_wallet"))


@wallet_bp.route("/wallet/process-fifo", methods=["POST"])
@login_required
def process_fifo():
    """Process next pending transaction in FIFO Queue order."""
    user = get_current_user()
    assert user is not None
    conn = get_db()
    res = process_next_pending_fifo(conn, user["wallet_id"])
    if res["success"]:
        flash(f"FIFO Queue processed {res['tx_ref']} successfully.", "success")
    else:
        flash(res["error"], "warning")
    return redirect(request.referrer or url_for("wallet.my_wallet"))


@wallet_bp.route("/wallet/process-priority", methods=["POST"])
@login_required
def process_priority():
    """Process highest-priority pending transaction using Max-Heap Priority Queue."""
    user = get_current_user()
    assert user is not None
    conn = get_db()
    res = process_highest_priority_pending(conn, user["wallet_id"])
    if res["success"]:
        flash(
            f"Priority Queue processed {res['tx_ref']} (Priority {res['priority']}) successfully.",
            "success",
        )
    else:
        flash(res["error"], "warning")
    return redirect(request.referrer or url_for("wallet.my_wallet"))


@wallet_bp.route("/notifications")
@login_required
def notifications():
    """Notifications feed page."""
    user = get_current_user()
    assert user is not None
    conn = get_db()
    items = get_user_notifications(conn, user["id"], limit=100)
    return render_template("notifications.html", user=user, notifications=items)


@wallet_bp.route("/notifications/<int:notif_id>/read", methods=["POST"])
@login_required
def read_notification(notif_id: int):
    user = get_current_user()
    assert user is not None
    conn = get_db()
    mark_notification_read(conn, notif_id, user["id"])
    conn.commit()
    return redirect(url_for("wallet.notifications"))


@wallet_bp.route("/notifications/read-all", methods=["POST"])
@login_required
def read_all_notifications():
    user = get_current_user()
    assert user is not None
    conn = get_db()
    mark_all_read(conn, user["id"])
    conn.commit()
    flash("All notifications marked as read.", "success")
    return redirect(url_for("wallet.notifications"))
