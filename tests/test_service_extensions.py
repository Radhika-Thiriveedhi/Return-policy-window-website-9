"""Unit tests for Batch 2 deadline, eligibility, policy, and notification service extensions."""
from datetime import date

from services.deadline_service import compute_business_days_between
from services.eligibility_service import compute_refund_amount, get_shop_request_breakdown, list_expiring_soon_purchases
from services.policy_service import list_shop_policies_sorted, validate_policy_parameters


def test_compute_business_days_between_handles_weekends_and_reverse():
    # Fri 2026-12-04 -> Tue 2026-12-08 counts Mon + Tue = 2 weekdays
    assert compute_business_days_between(date(2026, 12, 4), date(2026, 12, 8)) == 2
    assert compute_business_days_between(date(2026, 12, 8), date(2026, 12, 4)) == 0
    assert compute_business_days_between(date(2026, 12, 7), date(2026, 12, 7)) == 0



def test_compute_refund_amount_and_policy_parameter_validation():
    assert compute_refund_amount(200.0, 10.0, is_returnable=True) == (20.0, 180.0)
    assert compute_refund_amount(200.0, 10.0, is_returnable=False) == (0.0, 0.0)
    assert compute_refund_amount(-10.0, 5.0) == (0.0, 0.0)

    assert validate_policy_parameters(14, "calendar", "original_payment", 0.0)[0] is True
    assert validate_policy_parameters(-1, "calendar", "original_payment")[0] is False
    assert validate_policy_parameters(14, "lunar", "original_payment")[0] is False
    assert validate_policy_parameters(14, "calendar", "crypto")[0] is False
    assert validate_policy_parameters(14, "calendar", "store_credit", 150.0)[0] is False



def test_expiring_purchases_sorted_and_shop_breakdown(seeded_app):
    from models import Purchase, ReturnRequest, Shop

    with seeded_app.app_context():
        all_p = Purchase.query.all()
        expiring = list_expiring_soon_purchases(all_p, expiring_soon_days=3)
        assert isinstance(expiring, list)

        reqs = ReturnRequest.query.all()
        breakdown = get_shop_request_breakdown(reqs)
        assert sum(breakdown.values()) == len(reqs)

        shop = Shop.query.first()
        sorted_pols = list_shop_policies_sorted(shop.id)
        assert len(sorted_pols) >= 1 and sorted_pols[0].is_default is True



def test_notification_summary_consistency(seeded_app):
    from models import User
    from services.notification_service import get_notification_summary

    with seeded_app.app_context():
        user = User.query.filter_by(email="ananya.sharma@example.com").first()
        summary = get_notification_summary(user.id)
        assert summary["total"] == summary["unread"] + summary["read"]
