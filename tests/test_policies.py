"""Seller return policy creation, editing, versioning, and lookup tests."""
from models.return_policy import ReturnPolicy
from models.shop import Shop
from services.policy_service import count_active_shop_policies, get_policy_adoption_summary
from tests.conftest import login_as


def test_shop_owner_creates_and_updates_policy_version(seeded_client, seeded_app):
    login_as(seeded_client, "owner@soundcraft.shop", "ShopOwner@123")
    add_res = seeded_client.post(
        "/shop/policies/add",
        data={
            "title": "Holiday Extended 30-Day Return",
            "return_days": "30",
            "day_type": "calendar",
            "inclusive_deadline": "on",
            "timezone": "Asia/Kolkata",
            "refund_type": "store_credit",
            "conditions": "Extended seasonal gift window.",
            "requires_receipt": "on",
        },
        follow_redirects=True,
    )
    assert add_res.status_code == 200 and b"Return policy published" in add_res.data

    with seeded_app.app_context():
        pol = ReturnPolicy.query.filter_by(title="Holiday Extended 30-Day Return").first()
        assert pol is not None and pol.version == 1
        pol_id = pol.id

    edit_res = seeded_client.post(
        f"/shop/policies/{pol_id}/edit",
        data={
            "title": "Holiday Extended 35-Day Return",
            "return_days": "35",
            "day_type": "calendar",
            "refund_type": "original_payment",
            "timezone": "Asia/Kolkata",
            "is_active": "on",
        },
        follow_redirects=True,
    )
    assert edit_res.status_code == 200 and b"(v2)" in edit_res.data
