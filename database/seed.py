"""Seed sample demonstration users, wallets, transactions, and pending queue items."""

from __future__ import annotations
import sqlite3

from database.db import create_connection, init_db
from models.user import create_user
from models.wallet import create_wallet_for_user, format_inr
from services.notification_service import create_notification


def seed_demo_data(db_path: str | None = None, force: bool = False) -> bool:
    """Populate realistic sample accounts and transactions if database is empty."""
    conn = create_connection(db_path)
    try:
        existing = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"]
        if existing > 0 and not force:
            return False

        if force:
            conn.executescript(
                """
                DELETE FROM undo_stack_entries;
                DELETE FROM pending_transactions;
                DELETE FROM notifications;
                DELETE FROM transactions;
                DELETE FROM admin;
                DELETE FROM wallets;
                DELETE FROM users;
                """
            )

        conn.execute("BEGIN IMMEDIATE")

        # 1. Demo Users + Wallets
        admin_id = create_user(
            conn, "admin", "admin@cashflow.edu", "admin123", "Arjun Mehta", "+91 98201 10001", role="admin"
        )
        admin_w = create_wallet_for_user(conn, admin_id, 5000000)  # ₹50,000.00

        aarav_id = create_user(
            conn, "aarav", "aarav@cashflow.edu", "password123", "Aarav Sharma", "+91 98201 10002", role="user"
        )
        aarav_w = create_wallet_for_user(conn, aarav_id, 1845000)  # ₹18,450.00

        priya_id = create_user(
            conn, "priya", "priya@cashflow.edu", "password123", "Priya Patel", "+91 98201 10003", role="user"
        )
        priya_w = create_wallet_for_user(conn, priya_id, 2480000)  # ₹24,800.00

        rohan_id = create_user(
            conn, "rohan", "rohan@cashflow.edu", "password123", "Rohan Verma", "+91 98201 10004", role="user"
        )
        rohan_w = create_wallet_for_user(conn, rohan_id, 620000)  # ₹6,200.00

        sneha_id = create_user(
            conn, "sneha", "sneha@cashflow.edu", "password123", "Sneha Iyer", "+91 98201 10005", role="user"
        )
        sneha_w = create_wallet_for_user(conn, sneha_id, 3150000)  # ₹31,500.00

        # 2. Historical Transactions spanning recent months for rich analytics
        sample_txs = [
            # (tx_ref, sender_wid, receiver_wid, amount_paise, tx_type, category, desc, status, is_susp, susp_reason, created_at)
            ("TXN202609120001", None, aarav_w["id"], 2000000, "Money Added", "Top-Up", "Semester Allowance Top-Up", "Successful", 0, "", "2026-09-12 10:15:00"),
            ("TXN202609180002", aarav_w["id"], priya_w["id"], 145000, "Money Sent", "Food & Dining", "Team Cafe Lunch Split", "Successful", 0, "", "2026-09-18 13:40:00"),
            ("TXN202610040003", priya_w["id"], aarav_w["id"], 320000, "Money Sent", "Travel", "Weekend Train Ticket Share", "Successful", 0, "", "2026-10-04 09:20:00"),
            ("TXN202610150004", aarav_w["id"], rohan_w["id"], 240000, "Money Sent", "Bills & Utilities", "Hostel WiFi & Electricity Bill", "Successful", 0, "", "2026-10-15 18:05:00"),
            ("TXN202610220005", None, priya_w["id"], 1500000, "Money Added", "Top-Up", "UPI Bank Transfer Top-Up", "Successful", 0, "", "2026-10-22 11:10:00"),
            ("TXN202611020006", aarav_w["id"], sneha_w["id"], 480000, "Money Sent", "Shopping", "Project Hardware & Books", "Successful", 0, "", "2026-11-02 16:30:00"),
            ("TXN202611100007", sneha_w["id"], aarav_w["id"], 550000, "Money Sent", "Transfer", "Hackathon Prize Split", "Successful", 0, "", "2026-11-10 19:45:00"),
            ("TXN202611190008", aarav_w["id"], None, 250000, "Money Withdrawn", "Withdrawal", "HDFC Savings Withdrawal", "Successful", 0, "", "2026-11-19 14:12:00"),
            ("TXN202611280009", rohan_w["id"], priya_w["id"], 95000, "Money Sent", "Entertainment", "Movie Night Tickets", "Successful", 0, "", "2026-11-28 20:00:00"),
            ("TXN202612020010", None, aarav_w["id"], 1000000, "Money Added", "Top-Up", "December Budget Top-Up", "Successful", 0, "", "2026-12-02 09:30:00"),
            ("TXN202612050011", aarav_w["id"], priya_w["id"], 185000, "Money Sent", "Food & Dining", "Coffee & Snacks", "Successful", 0, "", "2026-12-05 15:25:00"),
            ("TXN202612070012", sneha_w["id"], rohan_w["id"], 3500000, "Money Sent", "Transfer", "High-Value Equipment Reimbursement", "Successful", 1, "High-value transaction (₹35,000.00) >= ₹25,000.00 threshold", "2026-12-07 11:50:00"),
            ("TXN202612090013", rohan_w["id"], aarav_w["id"], 990000, "Money Sent", "Transfer", "Attempted Large Transfer [Failed: Insufficient wallet balance]", "Failed", 0, "Insufficient wallet balance", "2026-12-09 17:10:00"),
            ("TXN202612100014", priya_w["id"], aarav_w["id"], 420000, "Money Sent", "Shopping", "Group Gift Contribution", "Successful", 0, "", "2026-12-10 12:00:00"),
        ]

        tx_id_map: dict[str, int] = {}
        for row in sample_txs:
            cur = conn.execute(
                """
                INSERT INTO transactions (
                    tx_ref, sender_wallet_id, receiver_wallet_id, amount_paise, tx_type,
                    category, description, status, is_suspicious, suspicious_reason, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                row,
            )
            tx_id_map[row[0]] = int(cur.lastrowid)

        # Undo stack entries for Aarav's recent eligible transactions
        for ref, label, amt in [
            ("TXN202612020010", "Add Money ₹10,000.00 (TXN202612020010)", 1000000),
            ("TXN202612050011", "Sent ₹1,850.00 to priya (TXN202612050011)", 185000),
        ]:
            conn.execute(
                """
                INSERT INTO undo_stack_entries (user_id, tx_id, operation_label, amount_paise)
                VALUES (?, ?, ?, ?)
                """,
                (aarav_id, tx_id_map[ref], label, amt),
            )

        # 3. Pending Transactions (for FIFO Queue & Priority Queue)
        pending_samples = [
            ("TXN20261211P001", aarav_w["id"], rohan_w["id"], 75000, 3, "Food & Dining", "Queued Canteen Settlement", "2026-12-11 10:05:00"),
            ("TXN20261211P002", aarav_w["id"], priya_w["id"], 220000, 9, "Bills & Utilities", "Urgent Lab Fee Transfer", "2026-12-11 10:15:00"),
            ("TXN20261211P003", priya_w["id"], sneha_w["id"], 150000, 6, "Travel", "Cab Booking Reimbursement", "2026-12-11 10:25:00"),
        ]
        for ref, swid, rwid, amt, prio, cat, desc, ts in pending_samples:
            cur = conn.execute(
                """
                INSERT INTO transactions (
                    tx_ref, sender_wallet_id, receiver_wallet_id, amount_paise, tx_type,
                    category, description, status, created_at
                ) VALUES (?, ?, ?, ?, 'Money Sent', ?, ?, 'Pending', ?)
                """,
                (ref, swid, rwid, amt, cat, desc, ts),
            )
            ptx_id = int(cur.lastrowid)
            conn.execute(
                """
                INSERT INTO pending_transactions (
                    tx_id, sender_wallet_id, receiver_wallet_id, amount_paise,
                    priority, category, description, enqueued_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (ptx_id, swid, rwid, amt, prio, cat, desc, ts),
            )

        # 4. Notifications
        create_notification(
            conn, aarav_id, "received", "Money Received",
            f"You received {format_inr(420000)} from Priya Patel ({priya_w['wallet_code']}). Ref: TXN202612100014",
            tx_id_map["TXN202612100014"],
        )
        create_notification(
            conn, aarav_id, "sent", "Money Sent",
            f"You sent {format_inr(185000)} to Priya Patel ({priya_w['wallet_code']}). Ref: TXN202612050011",
            tx_id_map["TXN202612050011"],
        )
        create_notification(
            conn, sneha_id, "security", "High-Value Transfer Alert",
            "Transfer TXN202612070012 (₹35,000.00) exceeded the ₹25,000.00 monitoring threshold.",
            tx_id_map["TXN202612070012"],
        )
        create_notification(
            conn, rohan_id, "failed", "Transaction Failed",
            "Transfer TXN202612090013 of ₹9,900.00 failed: Insufficient wallet balance.",
            tx_id_map["TXN202612090013"],
        )

        conn.commit()
        return True
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
    seeded = seed_demo_data(force=True)
    print("Database initialized and seeded:", seeded)
