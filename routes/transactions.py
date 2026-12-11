"""Transaction History, Filtering, Manual Sorting, Receipts, and Pandas CSV Export routes."""

from __future__ import annotations
from flask import Blueprint, Response, flash, redirect, render_template, request, url_for

from database.db import get_db
from models.transaction import get_transaction_by_ref
from routes import get_current_user, login_required
from services.transaction_service import (
    build_transaction_bst,
    build_transaction_linked_list,
    filter_and_sort_transactions,
    generate_pandas_csv_report,
)

transactions_bp = Blueprint("transactions", __name__)


def _extract_filters() -> dict:
    return {
        "search_tx": request.args.get("search_tx", "").strip(),
        "search_wallet": request.args.get("search_wallet", "").strip(),
        "tx_type": request.args.get("tx_type", "").strip(),
        "status": request.args.get("status", "").strip(),
        "date_from": request.args.get("date_from", "").strip(),
        "date_to": request.args.get("date_to", "").strip(),
        "min_amount": request.args.get("min_amount", "").strip(),
        "max_amount": request.args.get("max_amount", "").strip(),
    }


@transactions_bp.route("/transactions")
@login_required
def history():
    """Transaction History page powered by Linked List, BST, and Manual Sorting."""
    user = get_current_user()
    assert user is not None
    conn = get_db()
    viewer_wallet_id = None if user["role"] == "admin" and request.args.get("scope") == "all" else user["wallet_id"]

    filters = _extract_filters()
    sort_by = request.args.get("sort_by", "newest")
    algorithm = request.args.get("algorithm", "merge")

    records, sort_stats = filter_and_sort_transactions(
        conn, viewer_wallet_id, filters, sort_by=sort_by, algorithm=algorithm
    )

    linked_list = build_transaction_linked_list(conn, viewer_wallet_id, limit=25).display()
    bst = build_transaction_bst(conn, viewer_wallet_id, limit=50).display()

    return render_template(
        "transactions.html",
        user=user,
        transactions=records,
        filters=filters,
        sort_by=sort_by,
        algorithm=algorithm,
        sort_stats=sort_stats,
        linked_list=linked_list,
        bst=bst,
    )


@transactions_bp.route("/transactions/<tx_ref>")
@login_required
def detail(tx_ref: str):
    """Transaction Details & Printable Payment Receipt page."""
    user = get_current_user()
    assert user is not None
    conn = get_db()

    tx = get_transaction_by_ref(conn, tx_ref, viewer_wallet_id=user["wallet_id"])
    if not tx:
        flash("Transaction not found.", "danger")
        return redirect(url_for("transactions.history"))

    # Authorization: owner (sender/receiver) or admin
    if (
        user["role"] != "admin"
        and tx["sender_wallet_id"] != user["wallet_id"]
        and tx["receiver_wallet_id"] != user["wallet_id"]
    ):
        flash("You are not authorized to view that transaction.", "danger")
        return redirect(url_for("transactions.history"))

    return render_template("transaction_detail.html", user=user, tx=tx)


@transactions_bp.route("/transactions/<tx_ref>/receipt")
@login_required
def download_receipt(tx_ref: str):
    """Download a clean formatted payment receipt file."""
    user = get_current_user()
    assert user is not None
    conn = get_db()

    tx = get_transaction_by_ref(conn, tx_ref, viewer_wallet_id=user["wallet_id"])
    if not tx:
        flash("Transaction not found.", "danger")
        return redirect(url_for("transactions.history"))

    if (
        user["role"] != "admin"
        and tx["sender_wallet_id"] != user["wallet_id"]
        and tx["receiver_wallet_id"] != user["wallet_id"]
    ):
        flash("Unauthorized access.", "danger")
        return redirect(url_for("transactions.history"))

    receipt_html = render_template("receipt_download.html", tx=tx)
    return Response(
        receipt_html,
        mimetype="text/html",
        headers={"Content-Disposition": f"attachment; filename=CashFlow_Receipt_{tx['tx_ref']}.html"},
    )


@transactions_bp.route("/transactions/export-csv")
@login_required
def export_csv():
    """Download filtered transaction records as CSV generated with Pandas."""
    user = get_current_user()
    assert user is not None
    conn = get_db()
    viewer_wallet_id = None if user["role"] == "admin" and request.args.get("scope") == "all" else user["wallet_id"]

    filters = _extract_filters()
    sort_by = request.args.get("sort_by", "newest")
    algorithm = request.args.get("algorithm", "merge")
    records, _ = filter_and_sort_transactions(
        conn, viewer_wallet_id, filters, sort_by=sort_by, algorithm=algorithm
    )

    csv_data = generate_pandas_csv_report(records)
    return Response(
        csv_data,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=cashflow_transactions_report.csv"},
    )
