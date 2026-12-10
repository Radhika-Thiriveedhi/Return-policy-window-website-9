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
