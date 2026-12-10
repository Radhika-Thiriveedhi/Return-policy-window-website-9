"""Shop owner storefront profile, product catalog, and return review tests."""
from models.product import Product
from models.return_request import ReturnRequest
from tests.conftest import login_as


def test_shop_owner_manages_products_and_profile(seeded_client, seeded_app):
    login_as(seeded_client, "owner@soundcraft.shop", "ShopOwner@123")
    prof = seeded_client.post(
        "/shop/profile",
        data={
            "shop_name": "SoundCraft Pro Audio",
            "contact": "returns@soundcraft.shop",
            "support_email": "support@soundcraft.shop",
            "category": "Electronics",
            "default_timezone": "Asia/Kolkata",
        },
        follow_redirects=True,
    )
    assert prof.status_code == 200 and b"SoundCraft Pro Audio" in prof.data

    add_p = seeded_client.post(
        "/shop/products/add",
        data={"product_name": "Studio Condenser Mic", "category": "Electronics", "unit_price": "199.00"},
        follow_redirects=True,
    )
    assert add_p.status_code == 200 and b"Studio Condenser Mic" in add_p.data

    with seeded_app.app_context():
        prod = Product.query.filter_by(product_name="Studio Condenser Mic").first()
        assert prod is not None and prod.is_active is True
        pid = prod.id

    seeded_client.post(f"/shop/products/{pid}/toggle", follow_redirects=True)
    with seeded_app.app_context():
        assert Product.query.filter_by(id=pid).first().is_active is False



def test_shop_owner_reviews_return_ticket(seeded_client, seeded_app):
    login_as(seeded_client, "owner@nordichome.shop", "ShopOwner@123")
    with seeded_app.app_context():
        ticket = ReturnRequest.query.filter_by(status="pending").first() or ReturnRequest.query.first()
        owner_shop_id = ticket.shop_id
        from models.shop import Shop

        shop = Shop.query.filter_by(id=owner_shop_id).first()
        owner_email = shop.owner.email
        tid = ticket.id

    login_as(seeded_client, owner_email, "ShopOwner@123")
    res = seeded_client.post(
        f"/shop/return-requests/{tid}/review",
        data={"status": "approved", "shop_notes": "Packaging verified clean.", "refund_amount": "120.00"},
        follow_redirects=True,
    )
    assert res.status_code == 200
    with seeded_app.app_context():
        assert ReturnRequest.query.filter_by(id=tid).first().status == "approved"
