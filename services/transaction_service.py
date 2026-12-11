"""Transaction querying, DS integration (Linked List, BST, Sorting), Analytics, and Pandas CSV reports."""

from __future__ import annotations
import io
import sqlite3
from typing import Any, Optional

import pandas as pd

from data_structures.binary_search_tree import TransactionBST
from data_structures.linked_list import TransactionLinkedList
from data_structures.sorting_algorithms import sort_transactions
from models.transaction import get_all_transactions, get_transactions_for_wallet
from models.wallet import format_inr


def get_wallet_dashboard_stats(conn: sqlite3.Connection, wallet_id: int) -> dict[str, Any]:
    """Calculate dynamic wallet statistics directly from SQLite."""
    row_balance = conn.execute(
        "SELECT balance_paise, wallet_code, status FROM wallets WHERE id = ?",
        (wallet_id,),
    ).fetchone()
    balance_paise = int(row_balance["balance_paise"]) if row_balance else 0

    received_row = conn.execute(
        """
        SELECT COALESCE(SUM(amount_paise), 0) AS total
        FROM transactions
        WHERE status = 'Successful' AND (
            (receiver_wallet_id = ? AND sender_wallet_id IS NOT NULL)
            OR (receiver_wallet_id = ? AND tx_type = 'Money Added')
        )
        """,
        (wallet_id, wallet_id),
    ).fetchone()

    sent_row = conn.execute(
        """
        SELECT COALESCE(SUM(amount_paise), 0) AS total
        FROM transactions
        WHERE status = 'Successful' AND sender_wallet_id = ?
        """,
        (wallet_id,),
    ).fetchone()

    count_row = conn.execute(
        """
        SELECT COUNT(*) AS total_tx,
               COALESCE(SUM(CASE WHEN status = 'Pending' THEN 1 ELSE 0 END), 0) AS pending_tx,
               COALESCE(SUM(CASE WHEN status = 'Successful' THEN 1 ELSE 0 END), 0) AS success_tx,
               COALESCE(SUM(CASE WHEN status = 'Failed' THEN 1 ELSE 0 END), 0) AS failed_tx
        FROM transactions
        WHERE sender_wallet_id = ? OR receiver_wallet_id = ?
        """,
        (wallet_id, wallet_id),
    ).fetchone()

    total_received = int(received_row["total"]) if received_row else 0
    total_sent = int(sent_row["total"]) if sent_row else 0

    return {
        "wallet_code": row_balance["wallet_code"] if row_balance else "",
        "wallet_status": row_balance["status"] if row_balance else "active",
        "balance_paise": balance_paise,
        "balance_formatted": format_inr(balance_paise),
        "total_received_paise": total_received,
        "total_received_formatted": format_inr(total_received),
        "total_sent_paise": total_sent,
        "total_sent_formatted": format_inr(total_sent),
        "total_transactions": int(count_row["total_tx"]) if count_row else 0,
        "pending_transactions": int(count_row["pending_tx"]) if count_row else 0,
        "successful_transactions": int(count_row["success_tx"]) if count_row else 0,
        "failed_transactions": int(count_row["failed_tx"]) if count_row else 0,
    }


def build_transaction_linked_list(
    conn: sqlite3.Connection, wallet_id: Optional[int] = None, limit: int = 50
) -> TransactionLinkedList:
    """Load transactions into our manual Singly Linked List."""
    ll = TransactionLinkedList()
    records = (
        get_transactions_for_wallet(conn, wallet_id, limit=limit)
        if wallet_id is not None
        else get_all_transactions(conn, limit=limit)
    )
    # Insert oldest-to-newest at head so head is always newest transaction
    for tx in reversed(records):
        ll.insert_at_head(tx)
    return ll


def build_transaction_bst(
    conn: sqlite3.Connection, wallet_id: Optional[int] = None, limit: int = 100
) -> TransactionBST:
    """Index transactions by amount_paise using our manual Binary Search Tree."""
    bst = TransactionBST()
    records = (
        get_transactions_for_wallet(conn, wallet_id, limit=limit)
        if wallet_id is not None
        else get_all_transactions(conn, limit=limit)
    )
    for tx in records:
        bst.insert(tx)
    return bst


def filter_and_sort_transactions(
    conn: sqlite3.Connection,
    wallet_id: Optional[int],
    filters: dict[str, Any],
    sort_by: str = "newest",
    algorithm: str = "merge",
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Filter transactions by criteria and sort via manual algorithms."""
    records = (
        get_transactions_for_wallet(conn, wallet_id)
        if wallet_id is not None
        else get_all_transactions(conn)
    )

    search_tx = (filters.get("search_tx") or "").strip().lower()
    search_wallet = (filters.get("search_wallet") or "").strip().lower()
    tx_type = (filters.get("tx_type") or "").strip()
    status = (filters.get("status") or "").strip()
    date_from = (filters.get("date_from") or "").strip()
    date_to = (filters.get("date_to") or "").strip()
    min_amount = filters.get("min_amount")
    max_amount = filters.get("max_amount")

    filtered: list[dict[str, Any]] = []
    for tx in records:
        if search_tx and search_tx not in tx["tx_ref"].lower():
            continue
        if search_wallet:
            sw = (tx.get("sender_wallet_code") or "").lower()
            rw = (tx.get("receiver_wallet_code") or "").lower()
            su = (tx.get("sender_username") or "").lower()
            ru = (tx.get("receiver_username") or "").lower()
            if search_wallet not in sw and search_wallet not in rw and search_wallet not in su and search_wallet not in ru:
                continue
        if tx_type and tx["display_type"] != tx_type:
            continue
        if status and tx["status"] != status:
            continue
        tx_date = (tx.get("created_at") or "")[:10]
        if date_from and tx_date < date_from:
            continue
        if date_to and tx_date > date_to:
            continue
        if min_amount is not None and str(min_amount).strip() != "":
            try:
                if tx["amount_paise"] < int(float(min_amount) * 100):
                    continue
            except ValueError:
                pass
        if max_amount is not None and str(max_amount).strip() != "":
            try:
                if tx["amount_paise"] > int(float(max_amount) * 100):
                    continue
            except ValueError:
                pass
        filtered.append(tx)

    sort_map = {
        "newest": ("created_at", True),
        "oldest": ("created_at", False),
        "amount_desc": ("amount_paise", True),
        "amount_asc": ("amount_paise", False),
        "type": ("display_type", False),
    }
    key, reverse = sort_map.get(sort_by, ("created_at", True))
    sorted_records, sort_stats = sort_transactions(
        filtered, algorithm=algorithm, key=key, reverse=reverse
    )
    return sorted_records, sort_stats


def get_analytics_data(conn: sqlite3.Connection, wallet_id: Optional[int] = None) -> dict[str, Any]:
    """Compute comprehensive wallet or system-wide analytics for Chart.js dashboards."""
    records = (
        get_transactions_for_wallet(conn, wallet_id)
        if wallet_id is not None
        else get_all_transactions(conn)
    )
    successful = [tx for tx in records if tx["status"] == "Successful"]

    total_income_paise = 0
    total_expense_paise = 0
    highest_paise = 0
    category_totals: dict[str, int] = {}
    category_counts: dict[str, int] = {}
    monthly_map: dict[str, dict[str, int]] = {}
    daily_spending_paise = 0
    weekly_spending_paise = 0
    monthly_spending_paise = 0

    now_row = conn.execute(
        "SELECT date('now','localtime') AS today, date('now','localtime','-7 days') AS week_ago, strftime('%Y-%m','now','localtime') AS this_month"
    ).fetchone()
    today_str = now_row["today"]
    week_ago_str = now_row["week_ago"]
    this_month_str = now_row["this_month"]

    for tx in successful:
        amt = tx["amount_paise"]
        if amt > highest_paise:
            highest_paise = amt

        dt = (tx.get("created_at") or "")[:10]
        ym = (tx.get("created_at") or "")[:7]
        if ym not in monthly_map:
            monthly_map[ym] = {"income": 0, "expense": 0, "count": 0}
        monthly_map[ym]["count"] += 1

        is_income = tx["direction"] == "credit" if wallet_id is not None else tx["tx_type"] in ("Money Added", "Money Received")
        if is_income:
            total_income_paise += amt
            monthly_map[ym]["income"] += amt
        else:
            total_expense_paise += amt
            monthly_map[ym]["expense"] += amt
            if dt == today_str:
                daily_spending_paise += amt
            if dt >= week_ago_str:
                weekly_spending_paise += amt
            if ym == this_month_str:
                monthly_spending_paise += amt

        cat = tx.get("category") or "General"
        category_totals[cat] = category_totals.get(cat, 0) + amt
        category_counts[cat] = category_counts.get(cat, 0) + 1

    avg_paise = int(sum(tx["amount_paise"] for tx in successful) / len(successful)) if successful else 0
    top_category = (
        max(category_counts.items(), key=lambda item: item[1])[0]
        if category_counts
        else "N/A"
    )
    net_paise = total_income_paise - total_expense_paise

    sorted_months = sorted(monthly_map.keys())[-6:]
    monthly_labels = sorted_months
    monthly_income = [round(monthly_map[m]["income"] / 100, 2) for m in sorted_months]
    monthly_expense = [round(monthly_map[m]["expense"] / 100, 2) for m in sorted_months]
    monthly_counts = [monthly_map[m]["count"] for m in sorted_months]

    cat_labels = list(category_totals.keys())
    cat_values = [round(category_totals[c] / 100, 2) for c in cat_labels]

    return {
        "total_income_paise": total_income_paise,
        "total_income_formatted": format_inr(total_income_paise),
        "total_expense_paise": total_expense_paise,
        "total_expense_formatted": format_inr(total_expense_paise),
        "net_activity_paise": net_paise,
        "net_activity_formatted": format_inr(net_paise),
        "daily_spending_formatted": format_inr(daily_spending_paise),
        "weekly_spending_formatted": format_inr(weekly_spending_paise),
        "monthly_spending_formatted": format_inr(monthly_spending_paise),
        "highest_tx_formatted": format_inr(highest_paise),
        "avg_tx_formatted": format_inr(avg_paise),
        "top_category": top_category,
        "successful_count": len(successful),
        "total_count": len(records),
        "charts": {
            "monthly_labels": monthly_labels,
            "monthly_income": monthly_income,
            "monthly_expense": monthly_expense,
            "monthly_counts": monthly_counts,
            "category_labels": cat_labels,
            "category_values": cat_values,
        },
    }


def generate_pandas_csv_report(records: list[dict[str, Any]]) -> str:
    """Use Pandas to generate a clean downloadable CSV report from transactions."""
    if not records:
        df = pd.DataFrame(
            columns=[
                "Transaction ID",
                "Date & Time",
                "Type",
                "Category",
                "Sender",
                "Receiver",
                "Amount (INR)",
                "Status",
                "Description",
                "Suspicious Flag",
            ]
        )
    else:
        rows = [
            {
                "Transaction ID": r["tx_ref"],
                "Date & Time": r["created_at"],
                "Type": r.get("display_type", r["tx_type"]),
                "Category": r.get("category", "General"),
                "Sender": r.get("sender_label", ""),
                "Receiver": r.get("receiver_label", ""),
                "Amount (INR)": f"{r['amount_paise'] / 100:.2f}",
                "Status": r["status"],
                "Description": r.get("description", ""),
                "Suspicious Flag": "Yes" if r.get("is_suspicious") else "No",
            }
            for r in records
        ]
        df = pd.DataFrame(rows)

    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue()
