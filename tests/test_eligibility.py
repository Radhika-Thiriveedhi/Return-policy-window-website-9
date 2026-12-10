"""Five-point return eligibility and PDF summary tests."""

from __future__ import annotations

from datetime import date, timedelta

from app import create_app
from extensions import db
from models.product import Product
from models.purchase import Purchase
from models.return_request import ReturnRequest
from models.shop import Shop
from models.user import User
from services.deadline_service import calculate_deadline_date
from services.eligibility_service import evaluate_eligibility
from services.invoice_service import build_eligibility_pdf


def _setup_purchase(
    item_condition="tags_attached",
    packaging=True,
    tags=True,
    damaged=False,
    order_number="ORD-100",
    days_ago=2,
    return_days=10,
    restocking_fee=0.0,
    refund_type="original_payment",
):
    owner = User(name="Owner", email="owner@elig.test", role="shop_owner")
    owner.set_password("Secret123")
    buyer = User(name="Buyer", email="buyer@elig.test", role="customer")
    buyer.set_password("Secret123")
    db.session.add_all([owner, buyer])
    db.session.flush()

    shop = Shop(owner_id=owner.id, shop_name="EligShop", contact="help@elig.test")
    db.session.add(shop)
    db.session.flush()

    prod = Product(shop_id=shop.id, product_name="Trail Jacket", category="Apparel", unit_price=100.0)
    db.session.add(prod)
    db.session.flush()

    p_date = date.today() - timedelta(days=days_ago)
    purchase = Purchase(
        reference_code="RW-ELIG-1",
        user_id=buyer.id,
        shop_id=shop.id,
        product_id=prod.id,
        purchase_date=p_date,
        quantity=1,
        price=100.0,
        currency="USD",
        order_number=order_number,
        item_condition=item_condition,
        has_original_packaging=packaging,
        tags_intact=tags,
        is_damaged_or_defective=damaged,
        snapshot_policy_title="Standard Policy",
        snapshot_return_days=return_days,
        snapshot_day_type="calendar",
        snapshot_inclusive_deadline=True,
        snapshot_timezone="UTC",
        snapshot_conditions="Unused with tags and box.",
        snapshot_refund_type=refund_type,
        snapshot_requires_receipt=True,
        snapshot_requires_original_packaging=True,
        snapshot_requires_unused=True,
        snapshot_restocking_fee_pct=restocking_fee,
        computed_deadline_date=calculate_deadline_date(p_date, return_days),
    )
    db.session.add(purchase)
    db.session.flush()
    return purchase


def test_eligibility_passes_and_computes_restocking_fee():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        p = _setup_purchase(restocking_fee=10.0)
        report = evaluate_eligibility(p)
        assert report.is_eligible is True
        assert report.estimated_refund_amount == 90.0
        assert report.restocking_fee_amount == 10.0

        pdf = build_eligibility_pdf(p, report)
        assert pdf.getvalue().startswith(b"%PDF")
        db.session.remove()
        db.drop_all()


def test_condition_and_proof_failures_and_damage_override():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        p_used = _setup_purchase(item_condition="used", packaging=False, order_number="")
        rep = evaluate_eligibility(p_used)
        assert rep.is_eligible is False
        assert rep.overall_status == "action_needed"
        failed_keys = {c.key for c in rep.checks if not c.passed}
        assert "condition" in failed_keys
        assert "proof" in failed_keys

        # Damaged item qualifies for inspection even if opened
        p_used.is_damaged_or_defective = True
        p_used.order_number = "ORD-999"
        rep_damaged = evaluate_eligibility(p_used)
        assert rep_damaged.is_eligible is True
        db.session.remove()
        db.drop_all()


def test_duplicate_return_request_blocks_second_eligibility():
    app = create_app("testing")
    with app.app_context():
        db.create_all()
        p = _setup_purchase()
        req = ReturnRequest(
            ticket_code="RET-DUP-1",
            purchase_id=p.id,
            user_id=p.user_id,
            shop_id=p.shop_id,
            reason="size_fit",
            description="Slightly too small across shoulders.",
            status="pending",
        )
        db.session.add(req)
        db.session.commit()

        rep = evaluate_eligibility(p)
        assert rep.is_eligible is False
        assert rep.overall_status == "return_submitted"
        db.session.remove()
        db.drop_all()



def test_used_condition_and_missing_packaging_trigger_policy_failures():
    from types import SimpleNamespace
    from datetime import date
    from services.eligibility_service import evaluate_eligibility

    purchase = SimpleNamespace(
        id=1,
        purchase_date=date.today(),
        snapshot_return_days=14,
        snapshot_day_type="calendar",
        snapshot_inclusive_deadline=True,
        snapshot_timezone="Asia/Kolkata",
        snapshot_refund_type="original_payment",
        snapshot_requires_receipt=True,
        snapshot_requires_original_packaging=True,
        snapshot_requires_unused=True,
        snapshot_restocking_fee_pct=15.0,
        price=100.0,
        quantity=2,
        currency="USD",
        total_amount=200.0,
        item_condition="used",
        has_original_packaging=False,
        tags_intact=False,
        is_damaged_or_defective=False,
        invoice_filename=None,
        order_number=None,
        active_return_request=None,
    )
    rep = evaluate_eligibility(purchase)
    assert rep.is_eligible is False
    assert rep.restocking_fee_amount == 30.0
    assert rep.estimated_refund_amount == 170.0



def test_summarize_purchase_windows_counts_statuses(seeded_app):
    from models.purchase import Purchase
    from models.user import User
    from services.eligibility_service import summarize_purchase_windows

    with seeded_app.app_context():
        user = User.query.filter_by(email="ananya.sharma@example.com").first()
        summary = summarize_purchase_windows(Purchase.query.filter_by(user_id=user.id).all())
        assert summary["total"] >= 4
        assert summary["eligible"] + summary["expired"] <= summary["total"]
