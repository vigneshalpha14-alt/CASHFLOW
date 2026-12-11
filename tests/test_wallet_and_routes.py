"""Integration tests for CashFlow authentication, atomic wallet transfers, queues, undo, and routes."""

import os
import tempfile
import pytest

from app import create_app
from database.db import create_connection, init_db
from database.seed import seed_demo_data
from models.wallet import get_wallet_by_user_id
from services.wallet_service import (
    add_money,
    process_highest_priority_pending,
    process_next_pending_fifo,
    send_money,
    undo_latest_operation,
    withdraw_money,
)


@pytest.fixture()
def test_app():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    app = create_app({"TESTING": True, "DATABASE_PATH": db_path, "SECRET_KEY": "test-secret"})
    init_db(db_path)
    seed_demo_data(db_path, force=True)
    yield app
    if os.path.exists(db_path):
        os.remove(db_path)


@pytest.fixture()
def client(test_app):
    return test_app.test_client()


def test_registration_and_login_flow(client):
    res = client.post(
        "/register",
        data={
            "full_name": "Kavya Nair",
            "username": "kavya_nair",
            "email": "kavya@cashflow.edu",
            "phone": "9876543210",
            "password": "secret123",
            "confirm_password": "secret123",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Kavya" in res.data
    assert b"CFW100" in res.data

    # Logout and login again
    client.get("/logout", follow_redirects=True)
    login_res = client.post(
        "/login",
        data={"identifier": "kavya_nair", "password": "secret123"},
        follow_redirects=True,
    )
    assert login_res.status_code == 200
    assert b"Welcome back" in login_res.data


def test_wallet_service_add_send_withdraw_and_validations(test_app):
    conn = create_connection(test_app.config["DATABASE_PATH"])
    try:
        aarav = conn.execute("SELECT id FROM users WHERE username='aarav'").fetchone()["id"]
        priya = conn.execute("SELECT id FROM users WHERE username='priya'").fetchone()["id"]

        start_aarav = get_wallet_by_user_id(conn, aarav)["balance_paise"]
        start_priya = get_wallet_by_user_id(conn, priya)["balance_paise"]

        # 1. Add Money
        res_add = add_money(conn, aarav, "500.00", idempotency_key="IDEM-ADD-1")
        assert res_add["success"] is True
        assert get_wallet_by_user_id(conn, aarav)["balance_paise"] == start_aarav + 50000

        # 2. Duplicate prevention
        res_dup = add_money(conn, aarav, "500.00", idempotency_key="IDEM-ADD-1")
        assert res_dup["success"] is False
        assert res_dup.get("duplicate") is True

        # 3. Successful transfer
        res_send = send_money(conn, aarav, "priya", "250.00", description="Test transfer", idempotency_key="IDEM-SEND-1")
        assert res_send["success"] is True
        assert get_wallet_by_user_id(conn, aarav)["balance_paise"] == start_aarav + 25000
        assert get_wallet_by_user_id(conn, priya)["balance_paise"] == start_priya + 25000

        # 4. Self-transfer prevention
        res_self = send_money(conn, aarav, "aarav", "100.00")
        assert res_self["success"] is False

        # 5. Invalid recipient
        res_invalid = send_money(conn, aarav, "nonexistent_user_xyz", "100.00")
        assert res_invalid["success"] is False

        # 6. Insufficient balance
        res_insuff = send_money(conn, aarav, "priya", "99999.00")
        assert res_insuff["success"] is False
        assert "Insufficient balance" in res_insuff["error"]

        # 7. Withdraw money
        res_wd = withdraw_money(conn, aarav, "100.00", idempotency_key="IDEM-WD-1")
        assert res_wd["success"] is True
        assert get_wallet_by_user_id(conn, aarav)["balance_paise"] == start_aarav + 15000

        # 8. Undo latest operation (compensating transaction without deleting history)
        tx_count_before = conn.execute("SELECT COUNT(*) AS c FROM transactions").fetchone()["c"]
        res_undo = undo_latest_operation(conn, aarav)
        assert res_undo["success"] is True
        tx_count_after = conn.execute("SELECT COUNT(*) AS c FROM transactions").fetchone()["c"]
        assert tx_count_after == tx_count_before + 1
        assert get_wallet_by_user_id(conn, aarav)["balance_paise"] == start_aarav + 25000
    finally:
        conn.close()


def test_pending_fifo_and_priority_queue_processing(test_app):
    conn = create_connection(test_app.config["DATABASE_PATH"])
    try:
        aarav = conn.execute("SELECT id FROM users WHERE username='aarav'").fetchone()["id"]
        aarav_wid = get_wallet_by_user_id(conn, aarav)["id"]

        # Seeded pending items for Aarav include P001 (prio 3) and P002 (prio 9)
        res_prio = process_highest_priority_pending(conn, aarav_wid)
        assert res_prio["success"] is True
        assert res_prio["tx_ref"] == "TXN20261211P002"
        assert res_prio["priority"] == 9

        # Next FIFO item should be P001
        res_fifo = process_next_pending_fifo(conn, aarav_wid)
        assert res_fifo["success"] is True
        assert res_fifo["tx_ref"] == "TXN20261211P001"
    finally:
        conn.close()


def test_routes_ds_lab_analytics_csv_and_admin(client):
    # Login as user aarav
    client.post("/login", data={"identifier": "aarav", "password": "password123"})

    for path in [
        "/dashboard",
        "/wallet",
        "/wallet/add",
        "/wallet/send",
        "/wallet/withdraw",
        "/transactions",
        "/analytics",
        "/notifications",
        "/ds-lab",
        "/profile",
    ]:
        resp = client.get(path)
        assert resp.status_code == 200, f"Failed on {path}"

    # DS Lab API tests
    r_ll = client.post("/api/ds-lab/linked-list/insert", json={"tx_ref": "LAB100", "amount_inr": 450})
    assert r_ll.status_code == 200
    assert r_ll.get_json()["result"]["tx_ref"] == "LAB100"

    r_sort = client.post("/api/ds-lab/sort", json={"algorithm": "quick", "custom_amounts": "500, 120, 890, 200"})
    assert r_sort.status_code == 200
    amounts = [it["amount_paise"] for it in r_sort.get_json()["sorted_items"]]
    assert amounts == [12000, 20000, 50000, 89000]

    # Pandas CSV Export
    csv_resp = client.get("/transactions/export-csv")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.content_type
    assert b"Transaction ID" in csv_resp.data

    # Regular user blocked from /admin
    denied = client.get("/admin", follow_redirects=False)
    assert denied.status_code == 302

    # Admin login & access
    client.get("/logout")
    client.post("/login", data={"identifier": "admin", "password": "admin123"})
    admin_resp = client.get("/admin")
    assert admin_resp.status_code == 200
    assert b"Administrator Control Panel" in admin_resp.data
