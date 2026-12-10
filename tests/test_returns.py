"""End-to-end return workflow, file protection, shop review, and admin CSV tests."""

from __future__ import annotations

import io
from datetime import date, timedelta

import pytest

from app import create_app
from extensions import db
from models.notification import Notification
from models.product import Product
from models.purchase import Purchase
from models.return_request import ReturnHistory, ReturnRequest
from models.shop import Shop
from models.user import User
from services.policy_service import create_policy


@pytest.fixture()
def ctx(tmp_path):
    app = create_app("testing")
    app.config["UPLOAD_FOLDER"] = str(tmp_path / "uploads")
    app.config["INVOICE_UPLOAD_FOLDER"] = str(tmp_path / "uploads" / "invoices")
    app.config["PHOTO_UPLOAD_FOLDER"] = str(tmp_path / "uploads" / "product_photos")
    app.config["EVIDENCE_UPLOAD_FOLDER"] = str(tmp_path / "uploads" / "return_evidence")

    with app.app_context():
        db.create_all()
        owner = User(name="Shop Owner", email="shop@test.com", role="shop_owner")
        owner.set_password("Secret123")
        cust = User(name="Customer One", email="cust@test.com", role="customer")
        cust.set_password("Secret123")
        other_cust = User(name="Customer Two", email="other@test.com", role="customer")
        other_cust.set_password("Secret123")
        admin = User(name="Admin User", email="admin@test.com", role="admin")
        admin.set_password("Secret123")
        db.session.add_all([owner, cust, other_cust, admin])
        db.session.flush()

        shop = Shop(owner_id=owner.id, shop_name="Nordic Gear", contact="care@nordic.test")
        db.session.add(shop)
        db.session.flush()

        prod = Product(shop_id=shop.id, product_name="Insulated Flask", category="Accessories", unit_price=48.0)
        db.session.add(prod)
        db.session.flush()

        create_policy(shop=shop, title="10-Day Return", return_days=10, is_default=True)
        db.session.commit()

        yield {
            "app": app,
            "client": app.test_client(),
            "shop_id": shop.id,
            "product_id": prod.id,
            "owner_id": owner.id,
            "cust_id": cust.id,
        }
        db.session.remove()
        db.drop_all()


def test_full_purchase_upload_return_review_and_export(ctx):
    client = ctx["client"]

    # 1. Customer logs in & adds purchase with invoice PNG
    client.post("/auth/login", data={"email": "cust@test.com", "password": "Secret123"})
    add_res = client.post(
        "/customer/add-purchase",
        data={
            "seller_mode": "directory",
            "shop_id": str(ctx["shop_id"]),
            "product_id": str(ctx["product_id"]),
            "purchase_date": (date.today() - timedelta(days=2)).isoformat(),
            "quantity": "1",
            "price": "48.00",
            "currency": "USD",
            "order_number": "ORD-501",
            "item_condition": "tags_attached",
            "has_original_packaging": "on",
            "tags_intact": "on",
            "invoice_file": (io.BytesIO(b"fake-png-data"), "receipt.png"),
        },
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert add_res.status_code == 200
    assert b"Insulated Flask" in add_res.data

    purchase = Purchase.query.first()
    assert purchase is not None
    assert purchase.invoice_filename is not None

    # Customer can download PDF summary & view own invoice
    assert client.get(f"/customer/purchase/{purchase.id}/summary.pdf").status_code == 200
    assert client.get(f"/uploads/invoices/{purchase.invoice_filename}").status_code == 200

    # 2. Customer submits return request
    ret_res = client.post(
        f"/returns/request/{purchase.id}",
        data={
            "reason": "defective",
            "requested_resolution": "original_payment",
            "description": "Lid gasket leaks warm water when tilted.",
        },
        follow_redirects=True,
    )
    assert ret_res.status_code == 200
    ticket = ReturnRequest.query.first()
    assert ticket is not None
    assert ticket.status == "pending"

    # Shop owner notification was created
    owner_notif = Notification.query.filter_by(user_id=ctx["owner_id"]).first()
    assert owner_notif is not None

    # 3. Unrelated customer cannot open invoice or ticket (403)
    client.get("/auth/logout")
    client.post("/auth/login", data={"email": "other@test.com", "password": "Secret123"})
    assert client.get(f"/uploads/invoices/{purchase.invoice_filename}").status_code == 403
    assert client.get(f"/returns/details/{ticket.id}").status_code == 403

    # 4. Shop owner logs in and approves ticket
    client.get("/auth/logout")
    client.post("/auth/login", data={"email": "shop@test.com", "password": "Secret123"})
    review_res = client.post(
        f"/shop/return-requests/{ticket.id}/review",
        data={
            "status": "approved",
            "refund_amount": "48.00",
            "shop_notes": "Approved — prepaid label emailed.",
        },
        follow_redirects=True,
    )
    assert review_res.status_code == 200
    assert db.session.get(ReturnRequest, ticket.id).status == "approved"

    # History logged both submission & approval
    actions = {h.action for h in ReturnHistory.query.filter_by(purchase_id=purchase.id).all()}
    assert {"purchase_registered", "return_submitted", "return_approved"}.issubset(actions)

    # 5. Admin exports CSV report
    client.get("/auth/logout")
    client.post("/auth/login", data={"email": "admin@test.com", "password": "Secret123"})
    csv_res = client.get("/admin/reports/export.csv")
    assert csv_res.status_code == 200
    assert b"Insulated Flask" in csv_res.data


def test_custom_external_seller_and_password_reset(ctx):
    client = ctx["client"]

    # Password reset token link issuance + password update
    fp_res = client.post(
        "/auth/forgot-password",
        data={"action": "request", "email": "cust@test.com"},
    )
    assert fp_res.status_code == 200
    body = fp_res.get_data(as_text=True)
    assert "token=" in body
    token = body.split("token=")[1].split('"')[0]

    reset_res = client.post(
        "/auth/forgot-password",
        data={
            "action": "reset",
            "token": token,
            "password": "NewPassword9",
            "confirm_password": "NewPassword9",
        },
        follow_redirects=True,
    )
    assert reset_res.status_code == 200
    assert b"Password updated" in reset_res.data

    # Sign in with updated password and register purchase from external custom seller
    login_res = client.post(
        "/auth/login",
        data={"email": "cust@test.com", "password": "NewPassword9"},
        follow_redirects=True,
    )
    assert login_res.status_code == 200

    custom_res = client.post(
        "/customer/add-purchase",
        data={
            "seller_mode": "custom",
            "custom_seller_name": "American Eagle Outfitters",
            "custom_product_name": "Relaxed Denim Jacket",
            "custom_category": "Apparel & Fashion",
            "custom_return_days": "15",
            "custom_day_type": "calendar",
            "custom_inclusive_deadline": "on",
            "custom_timezone": "Asia/Dubai",
            "custom_refund_type": "original_payment",
            "custom_conditions": "Unwashed with tags attached.",
            "purchase_date": (date.today() - timedelta(days=3)).isoformat(),
            "quantity": "1",
            "price": "79.00",
            "currency": "USD",
            "order_number": "AE-99812",
            "item_condition": "tags_attached",
            "has_original_packaging": "on",
            "tags_intact": "on",
        },
        follow_redirects=True,
    )
    assert custom_res.status_code == 200
    assert b"American Eagle Outfitters" in custom_res.data
    assert b"Relaxed Denim Jacket" in custom_res.data




def test_customer_cancel_return_ticket_and_duplicate_cancel_guard(ctx):
    client = ctx["client"]
    client.post("/auth/login", data={"email": "cust@test.com", "password": "Secret123"})
    p = Purchase.query.filter_by(user_id=ctx["cust_id"]).first()
    if p is None:
        client.post(
            "/customer/add-purchase",
            data={
                "seller_mode": "directory",
                "shop_id": ctx["shop_id"],
                "product_id": ctx["product_id"],
                "purchase_date": date.today().isoformat(),
                "price": "48.00",
                "quantity": "1",
                "currency": "USD",
                "item_condition": "tags_attached",
                "has_original_packaging": "on",
                "tags_intact": "on",
                "order_number": "ORD-CANCEL-1",
            },
        )
        p = Purchase.query.filter_by(order_number="ORD-CANCEL-1").first()

    client.post(
        f"/returns/request/{p.id}",
        data={"reason": "size_fit", "description": "Need different fit before window ends.", "requested_resolution": "exchange_only"},
    )
    ticket = ReturnRequest.query.filter_by(purchase_id=p.id).order_by(ReturnRequest.id.desc()).first()
    cancel = client.post(f"/returns/cancel/{ticket.id}", follow_redirects=True)
    assert cancel.status_code == 200 and b"cancelled" in cancel.data.lower()
    assert ReturnRequest.query.filter_by(id=ticket.id).first().status == "cancelled"

    second = client.post(f"/returns/cancel/{ticket.id}", follow_redirects=True)
    assert b"Only pending or under-review" in second.data



def test_return_ticket_missing_id_and_foreign_user_blocked(ctx):
    client = ctx["client"]
    client.post("/auth/login", data={"email": "other@test.com", "password": "Secret123"})
    assert client.get("/returns/details/999999").status_code == 404
    t = ReturnRequest.query.first()
    if t:
        assert client.get(f"/returns/details/{t.id}").status_code == 403
        assert client.post(f"/returns/cancel/{t.id}").status_code == 403
