"""Deadline calculation tests: calendar/business days, inclusive cutoffs, timezones, and snapshot lock."""

from __future__ import annotations

from datetime import date, datetime, timezone

from app import create_app
from extensions import db
from models.product import Product
from models.purchase import Purchase
from models.shop import Shop
from models.user import User
from services.deadline_service import add_business_days, calculate_deadline_date, evaluate_deadline
from services.policy_service import create_policy, update_policy


def test_three_seller_calendar_deadlines():
    # Dec 5 + 7 = Dec 12; Dec 3 + 10 = Dec 13; Nov 20 + 15 = Dec 5
    d_headphones = evaluate_deadline(
        purchase_date=date(2026, 12, 5),
        return_days=7,
        day_type="calendar",
        as_of=date(2026, 12, 8),
    )
    d_shoes = evaluate_deadline(
        purchase_date=date(2026, 12, 3),
        return_days=10,
        day_type="calendar",
        as_of=date(2026, 12, 11),
    )
    d_backpack = evaluate_deadline(
        purchase_date=date(2026, 11, 20),
        return_days=15,
        day_type="calendar",
        as_of=date(2026, 12, 10),
    )

    assert d_headphones.deadline_date == date(2026, 12, 12)
    assert d_headphones.window_status == "eligible"
    assert d_shoes.deadline_date == date(2026, 12, 13)
    assert d_shoes.window_status == "expiring_soon"
    assert d_backpack.deadline_date == date(2026, 12, 5)
    assert d_backpack.window_status == "expired"
    assert d_backpack.is_within_window is False


def test_business_day_calculation_skips_weekends():
    # Friday 2026-12-04 + 3 business days -> Mon 7, Tue 8, Wed 9
    assert add_business_days(date(2026, 12, 4), 3) == date(2026, 12, 9)
    assert calculate_deadline_date(date(2026, 12, 4), 5, day_type="business") == date(2026, 12, 11)


def test_inclusive_vs_strict_exclusive_deadline():
    inclusive = evaluate_deadline(
        purchase_date=date(2026, 12, 1),
        return_days=7,
        inclusive_deadline=True,
        as_of=date(2026, 12, 8),
    )
    strict = evaluate_deadline(
        purchase_date=date(2026, 12, 1),
        return_days=7,
        inclusive_deadline=False,
        as_of=date(2026, 12, 8),
    )
    assert inclusive.is_within_window is True
    assert inclusive.window_status == "expiring_soon"
    assert strict.is_within_window is False
    assert strict.window_status == "expired"


def test_timezone_boundary_affects_current_date():
    # 2026-12-10 20:00 UTC is already 2026-12-11 01:30 in Asia/Kolkata (+05:30),
    # while still 2026-12-10 15:00 in America/New_York (-05:00).
    ref_utc = datetime(2026, 12, 10, 20, 0, tzinfo=timezone.utc)

    ny_result = evaluate_deadline(
        purchase_date=date(2026, 12, 3),
        return_days=7,
        timezone_name="America/New_York",
        as_of=ref_utc,
    )
    ist_result = evaluate_deadline(
        purchase_date=date(2026, 12, 3),
        return_days=7,
        timezone_name="Asia/Kolkata",
        as_of=ref_utc,
    )
    assert ny_result.current_date == date(2026, 12, 10)
    assert ny_result.is_within_window is True
    assert ist_result.current_date == date(2026, 12, 11)
    assert ist_result.is_within_window is False


def test_policy_edit_does_not_mutate_existing_purchase_snapshot():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        owner = User(name="Seller", email="seller@snap.test", role="shop_owner")
        owner.set_password("Secret123")
        cust = User(name="Buyer", email="buyer@snap.test", role="customer")
        cust.set_password("Secret123")
        db.session.add_all([owner, cust])
        db.session.flush()

        shop = Shop(owner_id=owner.id, shop_name="SnapGear", contact="hi@snap.test")
        db.session.add(shop)
        db.session.flush()

        prod = Product(shop_id=shop.id, product_name="Travel Mug", category="Home & Desk", unit_price=35.0)
        db.session.add(prod)
        db.session.flush()

        policy = create_policy(
            shop=shop,
            title="15-Day Standard",
            return_days=15,
            day_type="calendar",
            is_default=True,
        )
        db.session.flush()

        old_purchase = Purchase(
            reference_code="RW-2026-SNAP1",
            user_id=cust.id,
            shop_id=shop.id,
            product_id=prod.id,
            purchase_date=date(2026, 12, 1),
            quantity=1,
            price=35.0,
        )
        old_purchase.apply_policy_snapshot(policy)
        old_purchase.computed_deadline_date = calculate_deadline_date(date(2026, 12, 1), 15)
        db.session.add(old_purchase)
        db.session.commit()

        # Shop shortens policy from 15 days to 5 days
        update_policy(policy, title="5-Day Updated", return_days=5)
        db.session.commit()

        reloaded = db.session.get(Purchase, old_purchase.id)
        assert reloaded.snapshot_return_days == 15
        assert reloaded.snapshot_policy_title == "15-Day Standard"
        assert reloaded.computed_deadline_date == date(2026, 12, 16)
        db.session.remove()
        db.drop_all()



def test_invalid_timezone_falls_back_cleanly_and_urgency_buckets():
    from services.deadline_service import classify_urgency_bucket, evaluate_deadline

    res = evaluate_deadline(
        purchase_date=date(2026, 12, 1),
        return_days=5,
        timezone_name="Invalid/Timezone",
        as_of=date(2026, 12, 2),
    )
    assert res.timezone_name == "UTC"
    assert classify_urgency_bucket(1, True) == "critical"
    assert classify_urgency_bucket(3, True) == "soon"
    assert classify_urgency_bucket(6, True) == "safe"
    assert classify_urgency_bucket(0, False) == "expired"



def test_zero_day_final_sale_window_expires_immediately_next_day():
    from services.deadline_service import evaluate_deadline

    res = evaluate_deadline(
        purchase_date=date(2026, 12, 1),
        return_days=0,
        as_of=date(2026, 12, 2),
    )
    assert res.is_within_window is False
    assert res.is_returnable is False
    assert res.window_status == "non_returnable"
    assert res.days_remaining == -1
