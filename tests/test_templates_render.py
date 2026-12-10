"""Regression tests verifying all macro-refactored portals render cleanly with 200 OK."""
from tests.conftest import login_as


def test_all_customer_macro_templates_render_200(seeded_client, seeded_app):
    from models.purchase import Purchase
    from models.return_request import ReturnRequest
    from models.user import User

    login_as(seeded_client, "ananya.sharma@example.com", "Customer@123")
    with seeded_app.app_context():
        uid = User.query.filter_by(email="ananya.sharma@example.com").first().id
        p = Purchase.query.filter_by(user_id=uid).first()
        eligible_p = next(
            (x for x in Purchase.query.filter_by(user_id=uid).all() if x.snapshot_return_days >= 10),
            p,
        )
        t = ReturnRequest.query.filter_by(user_id=uid).first()
        pid, epid, tid = p.id, eligible_p.id, (t.id if t else None)

    for url in (
        "/customer/dashboard",
        "/customer/my-purchases",
        "/customer/add-purchase",
        f"/customer/purchase/{pid}",
        f"/returns/request/{epid}",
        "/customer/return-eligibility",
        "/customer/return-history",
        "/customer/notifications",
        "/customer/profile",
        "/returns/status",
    ):
        assert seeded_client.get(url).status_code == 200
    if tid:
        assert seeded_client.get(f"/returns/details/{tid}").status_code == 200



def test_shop_and_admin_portals_render_200(seeded_client):
    login_as(seeded_client, "owner@soundcraft.shop", "ShopOwner@123")
    for url in ("/shop/dashboard", "/shop/profile", "/shop/products", "/shop/products/add", "/shop/policies", "/shop/policies/add", "/shop/return-requests"):
        assert seeded_client.get(url).status_code == 200

    login_as(seeded_client, "admin@returnwindow.app", "Admin@123")
    for url in ("/admin/dashboard", "/admin/users", "/admin/shops", "/admin/policies", "/admin/purchases", "/admin/reports"):
        assert seeded_client.get(url).status_code == 200
