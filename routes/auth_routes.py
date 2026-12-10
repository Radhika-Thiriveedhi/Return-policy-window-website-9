"""Authentication routes: sign in, registration, logout, and tokenized password reset."""

from __future__ import annotations

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from extensions import db
from models.shop import Shop
from models.user import User
from services.policy_service import create_policy
from utils.helpers import CATEGORY_CHOICES, TIMEZONE_CHOICES, is_safe_redirect_url
from utils.validators import is_valid_email, is_valid_timezone, validate_password_strength

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def _role_home(role: str) -> str:
    if role == "admin":
        return url_for("admin.dashboard")
    if role == "shop_owner":
        return url_for("shop.dashboard")
    return url_for("customer.dashboard")


def _reset_serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="rw-password-reset")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(_role_home(current_user.role))

    if request.method == "POST":
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        remember = request.form.get("remember") == "on"

        user = User.query.filter(db.func.lower(User.email) == email).first()
        if user is None or not user.check_password(password):
            flash("Invalid email or password. Please check your credentials.", "danger")
            return render_template("auth/login.html", email=email), 401

        if not user.is_active:
            flash("This account has been deactivated by an administrator.", "danger")
            return render_template("auth/login.html", email=email), 403

        login_user(user, remember=remember)
        flash(f"Welcome back, {user.name.split()[0]}.", "success")

        next_url = request.args.get("next") or request.form.get("next")
        if next_url and is_safe_redirect_url(next_url):
            return redirect(next_url)
        return redirect(_role_home(user.role))

    return render_template("auth/login.html", email="")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(_role_home(current_user.role))

    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""
        role = (request.form.get("role") or "customer").strip().lower()
        timezone_name = (request.form.get("timezone") or "Asia/Kolkata").strip()
        shop_name = (request.form.get("shop_name") or "").strip()
        shop_category = (request.form.get("shop_category") or "General Retail").strip()
        shop_contact = (request.form.get("shop_contact") or "").strip()

        if role not in ("customer", "shop_owner"):
            role = "customer"

        errors = []
        if len(name) < 2:
            errors.append("Please enter your full name (at least 2 characters).")
        if not is_valid_email(email):
            errors.append("Please enter a valid email address.")
        elif User.query.filter(db.func.lower(User.email) == email).first():
            errors.append("An account with this email already exists.")

        ok_pw, pw_msg = validate_password_strength(password)
        if not ok_pw:
            errors.append(pw_msg)
        elif password != confirm_password:
            errors.append("Password confirmation does not match.")

        if not is_valid_timezone(timezone_name):
            timezone_name = "Asia/Kolkata"

        if role == "shop_owner" and len(shop_name) < 2:
            errors.append("Please enter your shop or store name.")

        if errors:
            for msg in errors:
                flash(msg, "danger")
            return (
                render_template(
                    "auth/register.html",
                    form_data=request.form,
                    timezones=TIMEZONE_CHOICES,
                    categories=CATEGORY_CHOICES,
                ),
                400,
            )

        user = User(
            name=name,
            email=email,
            role=role,
            timezone=timezone_name,
            alert_lead_days=3,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        if role == "shop_owner":
            shop = Shop(
                owner_id=user.id,
                shop_name=shop_name,
                contact=shop_contact or email,
                support_email=email,
                category=shop_category,
                default_timezone=timezone_name,
                is_verified=True,
                is_active=True,
            )
            db.session.add(shop)
            db.session.flush()
            create_policy(
                shop=shop,
                title=f"{shop_name} Standard 7-Day Return",
                return_days=7,
                day_type="calendar",
                inclusive_deadline=True,
                timezone_name=timezone_name,
                conditions="Items must be unused with original tags, packaging, and invoice.",
                refund_type="original_payment",
                is_default=True,
            )

        db.session.commit()
        login_user(user)
        flash("Account created successfully. Welcome to ReturnWindow.", "success")
        return redirect(_role_home(user.role))

    return render_template(
        "auth/register.html",
        form_data={},
        timezones=TIMEZONE_CHOICES,
        categories=CATEGORY_CHOICES,
    )


@auth_bp.route("/logout", methods=["POST", "GET"])
@login_required
def logout():
    logout_user()
    flash("You have been signed out.", "info")
    return redirect(url_for("public.index"))


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    token = request.args.get("token", "").strip()
    reset_link = None
    verified_email = None

    if token:
        try:
            verified_email = _reset_serializer().loads(token, max_age=1800)
        except (BadSignature, SignatureExpired):
            flash("This password reset link is invalid or has expired.", "danger")
            return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        action = request.form.get("action", "request")
        if action == "reset" and request.form.get("token"):
            post_token = request.form.get("token", "").strip()
            try:
                target_email = _reset_serializer().loads(post_token, max_age=1800)
            except (BadSignature, SignatureExpired):
                flash("Reset token expired. Please request a fresh link.", "danger")
                return redirect(url_for("auth.forgot_password"))

            new_pw = request.form.get("password") or ""
            confirm_pw = request.form.get("confirm_password") or ""
            ok_pw, pw_msg = validate_password_strength(new_pw)
            if not ok_pw:
                flash(pw_msg, "danger")
                return render_template(
                    "auth/forgot_password.html",
                    token=post_token,
                    verified_email=target_email,
                ), 400
            if new_pw != confirm_pw:
                flash("Password confirmation does not match.", "danger")
                return render_template(
                    "auth/forgot_password.html",
                    token=post_token,
                    verified_email=target_email,
                ), 400

            user = User.query.filter(db.func.lower(User.email) == target_email).first()
            if user:
                user.set_password(new_pw)
                db.session.commit()
                flash("Password updated. You can now sign in with your new password.", "success")
                return redirect(url_for("auth.login"))
        else:
            email = (request.form.get("email") or "").strip().lower()
            user = User.query.filter(db.func.lower(User.email) == email).first()
            if user:
                generated_token = _reset_serializer().dumps(user.email)
                reset_link = url_for("auth.forgot_password", token=generated_token, _external=True)
                flash(
                    "Reset link generated below (local app mode — no external email service required).",
                    "success",
                )
            else:
                flash(
                    "If that email is registered, a password reset link has been prepared.",
                    "info",
                )

    return render_template(
        "auth/forgot_password.html",
        token=token,
        verified_email=verified_email,
        reset_link=reset_link,
    )
