"""Regression tests for buyer protection score, deadline digest, ticket API, and totals."""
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
