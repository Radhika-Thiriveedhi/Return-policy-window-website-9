"""Authentication and role-based access control tests."""

from __future__ import annotations

import pytest

from app import create_app
from extensions import db
from models.shop import Shop
from models.user import User


@pytest.fixture()
def client(tmp_path):
    app = create_app("testing")
    app.config["UPLOAD_FOLDER"] = str(tmp_path / "uploads")
    app.config["INVOICE_UPLOAD_FOLDER"] = str(tmp_path / "uploads" / "invoices")
    app.config["PHOTO_UPLOAD_FOLDER"] = str(tmp_path / "uploads" / "product_photos")
    app.config["EVIDENCE_UPLOAD_FOLDER"] = str(tmp_path / "uploads" / "return_evidence")

    with app.app_context():
        db.create_all()
        yield app.test_client()
        db.session.remove()
        db.drop_all()


def test_customer_register_login_and_rbac(client):
    res = client.post(
        "/auth/register",
        data={
            "name": "Priya Nair",
            "email": "priya@example.com",
            "password": "Password1",
            "confirm_password": "Password1",
            "role": "customer",
            "timezone": "Asia/Kolkata",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Purchase &amp; Return Tracker" in res.data or b"Purchase & Return Tracker" in res.data

    # Customer cannot access shop or admin consoles
    assert client.get("/shop/dashboard").status_code == 403
    assert client.get("/admin/dashboard").status_code == 403

    client.get("/auth/logout", follow_redirects=True)
    bad = client.post(
        "/auth/login",
        data={"email": "priya@example.com", "password": "WrongPassword1"},
    )
    assert bad.status_code == 401


def test_shop_owner_registration_creates_storefront_and_default_policy(client):
    res = client.post(
        "/auth/register",
        data={
            "name": "Kabir Verma",
            "email": "kabir@craftstore.shop",
            "password": "Password1",
            "confirm_password": "Password1",
            "role": "shop_owner",
            "timezone": "Asia/Kolkata",
            "shop_name": "CraftStore Studio",
            "shop_category": "Home & Desk",
            "shop_contact": "returns@craftstore.shop",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"CraftStore Studio" in res.data

    with client.application.app_context():
        shop = Shop.query.filter_by(shop_name="CraftStore Studio").first()
        assert shop is not None
        assert shop.default_policy is not None
        assert shop.default_policy.return_days == 7

    assert client.get("/customer/dashboard").status_code == 403
    assert client.get("/admin/users").status_code == 403


def test_admin_user_suspension_blocks_login(client):
    with client.application.app_context():
        admin = User(name="Root Admin", email="admin@rw.test", role="admin")
        admin.set_password("AdminPass1")
        cust = User(name="Test Buyer", email="buyer@rw.test", role="customer")
        cust.set_password("BuyerPass1")
        db.session.add_all([admin, cust])
        db.session.commit()
        cust_id = cust.id

    client.post("/auth/login", data={"email": "admin@rw.test", "password": "AdminPass1"})
    toggle_res = client.post(f"/admin/users/{cust_id}/toggle", follow_redirects=True)
    assert toggle_res.status_code == 200

    client.get("/auth/logout")
    blocked = client.post(
        "/auth/login",
        data={"email": "buyer@rw.test", "password": "BuyerPass1"},
    )
    assert blocked.status_code == 403



def test_duplicate_email_and_weak_password_rejected_on_register(client):
    weak = client.post(
        "/auth/register",
        data={
            "name": "Dev",
            "email": "dev1@example.com",
            "password": "short",
            "confirm_password": "short",
        },
        follow_redirects=True,
    )
    assert weak.status_code == 400 and b"at least 8 characters" in weak.data

    ok = client.post(
        "/auth/register",
        data={
            "name": "Dev One",
            "email": "dev1@example.com",
            "password": "Password1",
            "confirm_password": "Password1",
        },
        follow_redirects=False,
    )
    assert ok.status_code == 302
    client.get("/auth/logout")

    dup = client.post(
        "/auth/register",
        data={
            "name": "Dev Clone",
            "email": "DEV1@example.com",
            "password": "Password1",
            "confirm_password": "Password1",
        },
        follow_redirects=True,
    )
    assert dup.status_code == 400 and b"already exists" in dup.data



def test_password_reset_rejects_tampered_token(client):
    res = client.post(
        "/auth/forgot-password",
        data={"action": "reset", "token": "tampered.reset.token", "password": "NewPass123", "confirm_password": "NewPass123"},
        follow_redirects=True,
    )
    assert res.status_code == 200 and (b"invalid" in res.data.lower() or b"expired" in res.data.lower())
