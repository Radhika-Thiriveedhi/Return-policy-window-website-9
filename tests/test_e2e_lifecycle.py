"""End-to-end buyer purchase, return submission, merchant refund, and PDF verification."""
from datetime import date

from models.purchase import Purchase
from models.return_request import ReturnRequest
from models.shop import Shop
from tests.conftest import login_as


def test_e2e_purchase_to_refunded_return_flow(seeded_client, seeded_app):
    # 1. Customer logs purchase for Nordic Home Desk
    login_as(seeded_client, "ananya.sharma@example.com", "Customer@123")
    with seeded_app.app_context():
        from models.user import User

        owner = User.query.filter_by(email="owner@nordichome.shop").first()
        shop = Shop.query.filter_by(owner_id=owner.id).first()
        prod = shop.products[0]
        sid, pid = shop.id, prod.id

    reg = seeded_client.post(
        "/customer/add-purchase",
        data={
            "seller_mode": "directory",
            "shop_id": str(sid),
            "product_id": str(pid),
            "purchase_date": date.today().isoformat(),
            "price": "135.00",
            "quantity": "1",
            "currency": "USD",
            "item_condition": "tags_attached",
            "has_original_packaging": "on",
            "tags_intact": "on",
            "order_number": "E2E-ORD-900",
        },
        follow_redirects=True,
    )
    assert reg.status_code == 200 and b"E2E-ORD-900" in reg.data

    with seeded_app.app_context():
        purchase = Purchase.query.filter_by(order_number="E2E-ORD-900").first()
        pur_id = purchase.id

    # 2. Customer files return ticket
    ret = seeded_client.post(
        f"/returns/request/{pur_id}",
        data={
            "reason": "damaged_in_transit",
            "description": "Rotary dimmer cracked upon unboxing delivery package.",
            "requested_resolution": "original_payment",
        },
        follow_redirects=True,
    )
    assert ret.status_code == 200

    with seeded_app.app_context():
        ticket = ReturnRequest.query.filter_by(purchase_id=pur_id).first()
        assert ticket is not None
        tid = ticket.id

    # 3. Shop owner approves & issues refund
    login_as(seeded_client, "owner@nordichome.shop", "ShopOwner@123")
    rev = seeded_client.post(
        f"/shop/return-requests/{tid}/review",
        data={"status": "refunded", "shop_notes": "Full refund processed.", "refund_amount": "135.00"},
        follow_redirects=True,
    )
    assert rev.status_code == 200

    with seeded_app.app_context():
        final = ReturnRequest.query.filter_by(id=tid).first()
        assert final.status == "refunded" and final.refund_amount == 135.0



def test_e2e_customer_can_export_pdf_after_return_lifecycle(seeded_client, seeded_app):
    login_as(seeded_client, "ananya.sharma@example.com", "Customer@123")
    with seeded_app.app_context():
        purchase = Purchase.query.filter_by(user_id=2).first() or Purchase.query.first()
        cust_email = purchase.customer.email
        pid = purchase.id
    if cust_email != "ananya.sharma@example.com":
        login_as(seeded_client, cust_email, "Customer@123")
    pdf = seeded_client.get(f"/customer/purchase/{pid}/summary.pdf")
    assert pdf.status_code == 200 and pdf.data[:4] == b"%PDF"
