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
