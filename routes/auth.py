"""Authentication, landing page, and user profile routes."""

from __future__ import annotations
import re
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from database.db import get_db
from models.user import (
    create_user,
    get_user_by_email,
    get_user_by_login,
    get_user_by_username,
    update_user_password,
    update_user_profile,
    verify_user_password,
)
from models.wallet import create_wallet_for_user, format_inr
from routes import get_current_user, login_required
from services.notification_service import create_notification

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/")
def index():
    """Welcome / Landing Page."""
    user = get_current_user()
    if user:
        return redirect(url_for("wallet.dashboard"))
    return render_template("index.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """User and Administrator login page."""
    if get_current_user():
        return redirect(url_for("wallet.dashboard"))

    if request.method == "POST":
        identifier = (request.form.get("identifier") or "").strip()
        password = request.form.get("password") or ""

        if not identifier or not password:
            flash("Please enter your username/email and password.", "danger")
            return render_template("login.html", identifier=identifier)

        conn = get_db()
        user = get_user_by_login(conn, identifier)
        if not user or not verify_user_password(user, password):
            flash("Invalid username/email or password.", "danger")
            return render_template("login.html", identifier=identifier)

        if not user["is_active"]:
            flash("Your account has been suspended by an administrator.", "danger")
            return render_template("login.html", identifier=identifier)

        session.clear()
        session["user_id"] = user["id"]
        session["role"] = user["role"]
        flash(f"Welcome back, {user['full_name']}!", "success")
        if user["role"] == "admin":
            return redirect(url_for("admin.dashboard"))
        return redirect(url_for("wallet.dashboard"))

    return render_template("login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    """Register a new CashFlow user and automatically provision their personal wallet."""
    if get_current_user():
        return redirect(url_for("wallet.dashboard"))

    if request.method == "POST":
        full_name = (request.form.get("full_name") or "").strip()
        username = (request.form.get("username") or "").strip().lower()
        email = (request.form.get("email") or "").strip().lower()
        phone = (request.form.get("phone") or "").strip()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        form_data = {
            "full_name": full_name,
            "username": username,
            "email": email,
            "phone": phone,
        }

        if not full_name or not username or not email or not password:
            flash("All required fields must be filled.", "danger")
            return render_template("register.html", form_data=form_data)

        if not re.match(r"^[a-zA-Z0-9_]{3,24}$", username):
            flash("Username must be 3-24 characters (letters, numbers, underscores).", "danger")
            return render_template("register.html", form_data=form_data)

        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            flash("Please provide a valid email address.", "danger")
            return render_template("register.html", form_data=form_data)

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("register.html", form_data=form_data)

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("register.html", form_data=form_data)

        conn = get_db()
        if get_user_by_username(conn, username):
            flash("That username is already taken.", "danger")
            return render_template("register.html", form_data=form_data)
        if get_user_by_email(conn, email):
            flash("That email address is already registered.", "danger")
            return render_template("register.html", form_data=form_data)

        try:
            conn.execute("BEGIN IMMEDIATE")
            user_id = create_user(
                conn,
                username=username,
                email=email,
                password=password,
                full_name=full_name,
                phone=phone,
                role="user",
            )
            wallet = create_wallet_for_user(conn, user_id, initial_balance_paise=0)
            create_notification(
                conn,
                user_id=user_id,
                notif_type="system",
                title="Welcome to CashFlow!",
                message=(
                    f"Your personal digital wallet {wallet['wallet_code']} has been created. "
                    f"Add funds anytime to start making instant transfers."
                ),
            )
            conn.commit()
        except Exception as exc:
            conn.rollback()
            flash(f"Registration failed: {exc}", "danger")
            return render_template("register.html", form_data=form_data)

        session.clear()
        session["user_id"] = user_id
        session["role"] = "user"
        flash(
            f"Account created! Your CashFlow Wallet ID is {wallet['wallet_code']}.",
            "success",
        )
        return redirect(url_for("wallet.dashboard"))

    return render_template("register.html", form_data={})


@auth_bp.route("/logout")
def logout():
    """Clear active user session and return to landing page."""
    session.clear()
    flash("You have been logged out securely.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """User Profile Management page."""
    user = get_current_user()
    assert user is not None
    conn = get_db()

    if request.method == "POST":
        action = request.form.get("action", "update_profile")
        if action == "update_profile":
            full_name = (request.form.get("full_name") or "").strip()
            email = (request.form.get("email") or "").strip().lower()
            phone = (request.form.get("phone") or "").strip()
            raw_threshold = request.form.get("low_balance_threshold") or "500"

            if not full_name or not email:
                flash("Full name and email are required.", "danger")
                return redirect(url_for("auth.profile"))

            existing_email = get_user_by_email(conn, email)
            if existing_email and existing_email["id"] != user["id"]:
                flash("Email is already used by another account.", "danger")
                return redirect(url_for("auth.profile"))

            try:
                threshold_paise = max(0, int(float(raw_threshold) * 100))
            except ValueError:
                flash("Invalid low balance threshold value.", "danger")
                return redirect(url_for("auth.profile"))

            update_user_profile(conn, user["id"], full_name, email, phone, threshold_paise)
            conn.commit()
            flash("Profile settings updated successfully.", "success")
            return redirect(url_for("auth.profile"))

        elif action == "change_password":
            current_pw = request.form.get("current_password") or ""
            new_pw = request.form.get("new_password") or ""
            confirm_pw = request.form.get("confirm_password") or ""

            if not verify_user_password(user, current_pw):
                flash("Current password is incorrect.", "danger")
                return redirect(url_for("auth.profile"))
            if len(new_pw) < 6:
                flash("New password must be at least 6 characters.", "danger")
                return redirect(url_for("auth.profile"))
            if new_pw != confirm_pw:
                flash("New passwords do not match.", "danger")
                return redirect(url_for("auth.profile"))

            update_user_password(conn, user["id"], new_pw)
            conn.commit()
            flash("Password changed successfully.", "success")
            return redirect(url_for("auth.profile"))

    threshold_inr = round(user["low_balance_threshold_paise"] / 100, 2)
    return render_template(
        "profile.html",
        user=user,
        threshold_inr=threshold_inr,
        threshold_formatted=format_inr(user["low_balance_threshold_paise"]),
    )
