"""Admin user suspension, storefront moderation, policy toggles, and reports tests."""
from models.return_policy import ReturnPolicy
from models.shop import Shop
from models.user import User
from tests.conftest import login_as


def test_admin_toggles_shop_verification_active_and_policies(seeded_client, seeded_app):
    login_as(seeded_client, "admin@returnwindow.app", "Admin@123")
    with seeded_app.app_context():
        shop = Shop.query.first()
        pol = ReturnPolicy.query.first()
        sid, pid = shop.id, pol.id
        was_verified = shop.is_verified

    seeded_client.post(f"/admin/shops/{sid}/verify", follow_redirects=True)
    with seeded_app.app_context():
        assert Shop.query.filter_by(id=sid).first().is_verified is (not was_verified)

    seeded_client.post(f"/admin/policies/{pid}/toggle", follow_redirects=True)
    with seeded_app.app_context():
        assert ReturnPolicy.query.filter_by(id=pid).first().is_active is False

    assert seeded_client.get("/admin/reports").status_code == 200
    assert seeded_client.get("/admin/purchases").status_code == 200



def test_admin_cannot_self_suspend_account(seeded_client, seeded_app):
    login_as(seeded_client, "admin@returnwindow.app", "Admin@123")
    with seeded_app.app_context():
        admin_id = User.query.filter_by(email="admin@returnwindow.app").first().id
    res = seeded_client.post(f"/admin/users/{admin_id}/toggle", follow_redirects=True)
    assert b"cannot deactivate" in res.data.lower()
    with seeded_app.app_context():
        assert User.query.filter_by(id=admin_id).first().is_active is True
