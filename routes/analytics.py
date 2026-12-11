"""Transaction Analytics and Monthly Pandas Reporting routes."""

from __future__ import annotations
from flask import Blueprint, Response, jsonify, render_template, request

from database.db import get_db
from routes import get_current_user, login_required
from services.transaction_service import (
    filter_and_sort_transactions,
    generate_pandas_csv_report,
    get_analytics_data,
)

analytics_bp = Blueprint("analytics", __name__)


@analytics_bp.route("/analytics")
@login_required
def overview():
    """Interactive Transaction Analytics page with Chart.js visualizations."""
    user = get_current_user()
    assert user is not None
    conn = get_db()
    analytics = get_analytics_data(conn, user["wallet_id"])
    return render_template("analytics.html", user=user, analytics=analytics)


@analytics_bp.route("/api/analytics/summary")
@login_required
def api_summary():
    """JSON endpoint supplying real-time Chart.js data."""
    user = get_current_user()
    assert user is not None
    conn = get_db()
    scope = request.args.get("scope", "wallet")
    wallet_id = None if (scope == "system" and user["role"] == "admin") else user["wallet_id"]
    return jsonify(get_analytics_data(conn, wallet_id))


@analytics_bp.route("/analytics/export-monthly-csv")
@login_required
def export_monthly_csv():
    """Export current month's transactions via Pandas CSV."""
    user = get_current_user()
    assert user is not None
    conn = get_db()
    month_prefix = conn.execute("SELECT strftime('%Y-%m', 'now', 'localtime') AS ym").fetchone()["ym"]
    records, _ = filter_and_sort_transactions(
        conn,
        user["wallet_id"],
        {"date_from": f"{month_prefix}-01"},
        sort_by="newest",
        algorithm="merge",
    )
    csv_data = generate_pandas_csv_report(records)
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename=cashflow_monthly_{month_prefix}.csv"},
    )
