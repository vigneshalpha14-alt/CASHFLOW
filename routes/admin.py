"""Administrator Dashboard and Monitoring routes."""

from __future__ import annotations
from flask import Blueprint, Response, flash, redirect, render_template, request, url_for

from database.db import get_db
from models.transaction import get_all_transactions, get_transactions_for_wallet
from models.user import get_user_by_id, list_all_users_with_wallets, set_user_active_status
from models.wallet import format_inr
from routes import admin_required, get_current_user
from services.transaction_service import generate_pandas_csv_report, get_analytics_data
from services.wallet_service import (
    build_pending_queue,
    build_priority_queue,
    process_highest_priority_pending,
    process_next_pending_fifo,
)

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("")
@admin_required
def dashboard():
    """Admin Dashboard: system KPIs, user directory, suspicious alerts, pending queue."""
    admin_user = get_current_user()
    conn = get_db()

    search_user = request.args.get("search_user", "").strip()
    users = list_all_users_with_wallets(conn, search=search_user)
    for u in users:
        u["balance_formatted"] = format_inr(u.get("balance_paise", 0))

    kpi_row = conn.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM users) AS total_users,
            (SELECT COALESCE(SUM(balance_paise), 0) FROM wallets) AS total_balance_paise,
            (SELECT COUNT(*) FROM transactions) AS total_tx,
            (SELECT COALESCE(SUM(CASE WHEN status = 'Successful' THEN 1 ELSE 0 END), 0) FROM transactions) AS success_tx,
            (SELECT COALESCE(SUM(CASE WHEN status = 'Pending' THEN 1 ELSE 0 END), 0) FROM transactions) AS pending_tx,
            (SELECT COALESCE(SUM(CASE WHEN status = 'Failed' THEN 1 ELSE 0 END), 0) FROM transactions) AS failed_tx,
            (SELECT COALESCE(SUM(CASE WHEN is_suspicious = 1 THEN 1 ELSE 0 END), 0) FROM transactions) AS suspicious_tx
        """
    ).fetchone()

    kpis = dict(kpi_row)
    kpis["total_balance_formatted"] = format_inr(kpis["total_balance_paise"])

    all_txs = get_all_transactions(conn, limit=30)
    suspicious_txs = [tx for tx in all_txs if tx.get("is_suspicious")]
    system_analytics = get_analytics_data(conn, wallet_id=None)
    pending_queue = build_pending_queue(conn, wallet_id=None).display()
    priority_queue = build_priority_queue(conn, wallet_id=None).display()

    selected_user = None
    selected_user_txs = []
    inspect_user_id = request.args.get("inspect_user_id")
    if inspect_user_id and inspect_user_id.isdigit():
        selected_user = get_user_by_id(conn, int(inspect_user_id))
        if selected_user and selected_user.get("wallet_id"):
            selected_user["balance_formatted"] = format_inr(selected_user["balance_paise"])
            selected_user_txs = get_transactions_for_wallet(conn, selected_user["wallet_id"], limit=25)

    return render_template(
        "admin.html",
        user=admin_user,
        kpis=kpis,
        users=users,
        search_user=search_user,
        recent_txs=all_txs,
        suspicious_txs=suspicious_txs,
        system_analytics=system_analytics,
        pending_queue=pending_queue,
        priority_queue=priority_queue,
        selected_user=selected_user,
        selected_user_txs=selected_user_txs,
    )


@admin_bp.route("/users/<int:user_id>/toggle-status", methods=["POST"])
@admin_required
def toggle_user_status(user_id: int):
    """Suspend or reactivate a user account."""
    admin_user = get_current_user()
    assert admin_user is not None
    if admin_user["id"] == user_id:
        flash("Administrators cannot suspend their own account.", "warning")
        return redirect(url_for("admin.dashboard"))

    conn = get_db()
    target = get_user_by_id(conn, user_id)
    if not target:
        flash("User not found.", "danger")
        return redirect(url_for("admin.dashboard"))

    new_state = not bool(target["is_active"])
    set_user_active_status(conn, user_id, new_state)
    conn.commit()
    flash(
        f"Account '{target['username']}' {'reactivated' if new_state else 'suspended'}.",
        "success",
    )
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/process-fifo", methods=["POST"])
@admin_required
def admin_process_fifo():
    conn = get_db()
    res = process_next_pending_fifo(conn, wallet_id=None)
    if res["success"]:
        flash(f"Global FIFO Queue processed {res['tx_ref']}.", "success")
    else:
        flash(res["error"], "warning")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/process-priority", methods=["POST"])
@admin_required
def admin_process_priority():
    conn = get_db()
    res = process_highest_priority_pending(conn, wallet_id=None)
    if res["success"]:
        flash(f"Global Priority Queue processed {res['tx_ref']} (P={res['priority']}).", "success")
    else:
        flash(res["error"], "warning")
    return redirect(url_for("admin.dashboard"))


@admin_bp.route("/export-report")
@admin_required
def export_system_report():
    """Export all platform transactions as a Pandas CSV report."""
    conn = get_db()
    records = get_all_transactions(conn)
    csv_data = generate_pandas_csv_report(records)
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=cashflow_system_admin_report.csv"},
    )
