"""Customer purchase editing, PDF packet download, and safe deletion tests."""
from models.purchase import Purchase
from models.user import User
from tests.conftest import login_as


def test_customer_edit_purchase_and_pdf_export(seeded_client, seeded_app):
    login_as(seeded_client, "ananya.sharma@example.com", "Customer@123")
    with seeded_app.app_context():
        user = User.query.filter_by(email="ananya.sharma@example.com").first()
        purchase = next(p for p in Purchase.query.filter_by(user_id=user.id).all() if not p.active_return_request)
        pid = purchase.id

    edit_res = seeded_client.post(
        f"/customer/purchase/{pid}/edit",
        data={
            "purchase_date": purchase.purchase_date.isoformat(),
            "price": "189.00",
            "quantity": "1",
            "currency": "USD",
            "item_condition": "tags_attached",
            "has_original_packaging": "on",
            "tags_intact": "on",
            "notes": "Updated receipt reference.",
        },
        follow_redirects=True,
    )
    assert edit_res.status_code == 200

    pdf_res = seeded_client.get(f"/customer/purchase/{pid}/summary.pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.data[:4] == b"%PDF"



def test_cross_customer_purchase_isolation_and_delete_guard(seeded_client, seeded_app):
    login_as(seeded_client, "marcus.chen@example.com", "Customer@123")
    with seeded_app.app_context():
        ananya = User.query.filter_by(email="ananya.sharma@example.com").first()
        other_p = Purchase.query.filter_by(user_id=ananya.id).first()
        other_id = other_p.id

    assert seeded_client.get(f"/customer/purchase/{other_id}").status_code == 403
    assert seeded_client.get(f"/customer/purchase/{other_id}/summary.pdf").status_code == 403
    assert seeded_client.post(f"/customer/purchase/{other_id}/delete").status_code == 403



def test_customer_cannot_delete_purchase_with_active_return_request(seeded_client, seeded_app):
    from models.return_request import ReturnRequest

    with seeded_app.app_context():
        t = ReturnRequest.query.filter(ReturnRequest.status.in_(["pending", "under_review"])).first()
        pid = t.purchase_id
        email = t.customer.email

    login_as(seeded_client, email, "Customer@123")
    res = seeded_client.post(f"/customer/purchase/{pid}/delete", follow_redirects=True)
    assert res.status_code == 200
    with seeded_app.app_context():
        assert Purchase.query.filter_by(id=pid).first() is not None



def test_customer_profile_updates_lead_days_bounds(seeded_client, seeded_app):
    from models.user import User

    login_as(seeded_client, "ananya.sharma@example.com", "Customer@123")
    seeded_client.post(
        "/customer/profile",
        data={"action": "profile", "name": "Ananya Sharma", "timezone": "Asia/Kolkata", "alert_lead_days": "99"},
        follow_redirects=True,
    )
    with seeded_app.app_context():
        assert User.query.filter_by(email="ananya.sharma@example.com").first().alert_lead_days == 14
