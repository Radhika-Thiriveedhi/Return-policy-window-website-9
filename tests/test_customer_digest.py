"""Comprehensive tests for buyer readiness scores, deadline digests, and ticket JSON endpoints."""
from models import Purchase, ReturnRequest, User
from services.eligibility_service import compute_buyer_protection_score
from services.notification_service import build_customer_digest_items
from tests.conftest import login_as


def test_compute_buyer_protection_score_and_digest(seeded_app):
    with seeded_app.app_context():
        assert compute_buyer_protection_score([]) == {"purchases": 0, "with_proof": 0, "score": 0, "tier": "Starter"}
        user = User.query.filter_by(email="ananya.sharma@example.com").first()
        ps = Purchase.query.filter_by(user_id=user.id).all()
        score_info = compute_buyer_protection_score(ps)
        assert score_info["purchases"] == len(ps) and 0 <= score_info["score"] <= 100

        digest = build_customer_digest_items(user, limit=10)
        days = [item["days_remaining"] for item in digest]
        assert days == sorted(days)



def test_customer_digest_and_protection_score_apis(seeded_client):
    assert seeded_client.get("/customer/api/digest").status_code == 302
    assert seeded_client.get("/customer/api/protection-score").status_code == 302

    login_as(seeded_client, "ananya.sharma@example.com", "Customer@123")
    dig = seeded_client.get("/customer/api/digest")
    assert dig.status_code == 200 and "items" in dig.get_json()

    prot = seeded_client.get("/customer/api/protection-score")
    assert prot.status_code == 200 and "tier" in prot.get_json()



def test_return_ticket_details_api_ownership_and_404(seeded_client, seeded_app):
    login_as(seeded_client, "ananya.sharma@example.com", "Customer@123")
    with seeded_app.app_context():
        uid = User.query.filter_by(email="ananya.sharma@example.com").first().id
        ticket = ReturnRequest.query.filter_by(user_id=uid).first()
        tid = ticket.id

    ok = seeded_client.get(f"/returns/api/ticket/{tid}")
    assert ok.status_code == 200 and ok.get_json()["id"] == tid
    assert seeded_client.get("/returns/api/ticket/999999").status_code == 404

    login_as(seeded_client, "marcus.chen@example.com", "Customer@123")
    assert seeded_client.get(f"/returns/api/ticket/{tid}").status_code == 403



def test_format_currency_total_with_none_and_decimals():
    from utils.helpers import format_currency_total

    assert format_currency_total([10.5, None, 4.5], "USD") == "$15.00"
    assert format_currency_total([], "INR") == "₹0.00"



def test_admin_can_inspect_any_return_ticket_via_api(seeded_client, seeded_app):
    login_as(seeded_client, "admin@returnwindow.app", "Admin@123")
    with seeded_app.app_context():
        tid = ReturnRequest.query.first().id

    res = seeded_client.get(f"/returns/api/ticket/{tid}")
    assert res.status_code == 200 and "ticket_code" in res.get_json()



def test_shop_owner_cannot_hit_customer_digest_or_score_apis(seeded_client):
    login_as(seeded_client, "owner@soundcraft.shop", "ShopOwner@123")
    assert seeded_client.get("/customer/api/digest").status_code == 403
    assert seeded_client.get("/customer/api/protection-score").status_code == 403



def test_customer_digest_respects_limit_parameter(seeded_app):
    with seeded_app.app_context():
        user = User.query.filter_by(email="ananya.sharma@example.com").first()
        limited = build_customer_digest_items(user, limit=1)
        assert len(limited) <= 1
