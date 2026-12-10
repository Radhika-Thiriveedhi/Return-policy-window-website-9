"""Idempotent realistic demo data seeder for ReturnWindow."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone

from extensions import db
from models.notification import Notification
from models.product import Product
from models.purchase import Purchase
from models.return_policy import ReturnPolicy
from models.return_request import ReturnHistory, ReturnRequest
from models.shop import Shop
from models.user import User
from services.deadline_service import calculate_deadline_date
from services.eligibility_service import evaluate_eligibility


def seed_demo_data() -> None:
    """Populate realistic shops, policies, purchases, and return tickets on an empty DB."""
    if User.query.first() is not None:
        return

    today = date.today()

    # Users
    admin = User(
        name="Radhika Thiriveedhi",
        email="admin@returnwindow.app",
        role="admin",
        timezone="Asia/Kolkata",
        alert_lead_days=3,
    )
    admin.set_password("Admin@123")

    customer = User(
        name="Ananya Sharma",
        email="ananya.sharma@example.com",
        role="customer",
        timezone="Asia/Kolkata",
        alert_lead_days=3,
        phone="+91 98490 22140",
    )
    customer.set_password("Customer@123")

    customer_two = User(
        name="Marcus Chen",
        email="marcus.chen@example.com",
        role="customer",
        timezone="America/New_York",
        alert_lead_days=3,
    )
    customer_two.set_password("Customer@123")

    owner_sound = User(
        name="Vikram Nair",
        email="owner@soundcraft.shop",
        role="shop_owner",
        timezone="Asia/Kolkata",
        phone="+91 80 4120 7788",
    )
    owner_sound.set_password("ShopOwner@123")

    owner_stride = User(
        name="Meera Kapoor",
        email="owner@stridegear.shop",
        role="shop_owner",
        timezone="Asia/Kolkata",
        phone="+91 22 6641 9012",
    )
    owner_stride.set_password("ShopOwner@123")

    owner_oak = User(
        name="Daniel Brooks",
        email="owner@oakandpack.shop",
        role="shop_owner",
        timezone="America/New_York",
        phone="+1 212 555 0148",
    )
    owner_oak.set_password("ShopOwner@123")

    owner_nordic = User(
        name="Freja Lindqvist",
        email="owner@nordichome.shop",
        role="shop_owner",
        timezone="Europe/London",
        phone="+44 20 7946 0321",
    )
    owner_nordic.set_password("ShopOwner@123")

    db.session.add_all(
        [admin, customer, customer_two, owner_sound, owner_stride, owner_oak, owner_nordic]
    )
    db.session.flush()

    # Shops
    shop_sound = Shop(
        owner_id=owner_sound.id,
        shop_name="SoundCraft Audio",
        contact="returns@soundcraft.shop · +91 80 4120 7788",
        support_email="returns@soundcraft.shop",
        support_phone="+91 80 4120 7788",
        website_url="https://soundcraft.shop",
        return_address="Plot 42, Indiranagar 100ft Rd, Bengaluru 560038",
        category="Electronics",
        default_timezone="Asia/Kolkata",
        is_verified=True,
    )
    shop_stride = Shop(
        owner_id=owner_stride.id,
        shop_name="StrideGear Athletics",
        contact="care@stridegear.shop · +91 22 6641 9012",
        support_email="care@stridegear.shop",
        support_phone="+91 22 6641 9012",
        website_url="https://stridegear.shop",
        return_address="Unit 14, Lower Parel Mill Compound, Mumbai 400013",
        category="Footwear",
        default_timezone="Asia/Kolkata",
        is_verified=True,
    )
    shop_oak = Shop(
        owner_id=owner_oak.id,
        shop_name="Oak & Pack Carry Co.",
        contact="support@oakandpack.shop · +1 212 555 0148",
        support_email="support@oakandpack.shop",
        support_phone="+1 212 555 0148",
        website_url="https://oakandpack.shop",
        return_address="218 Mercer St, Suite 4B, New York, NY 10012",
        category="Bags & Travel",
        default_timezone="America/New_York",
        is_verified=True,
    )
    shop_nordic = Shop(
        owner_id=owner_nordic.id,
        shop_name="Nordic Desk & Home",
        contact="hello@nordichome.shop · +44 20 7946 0321",
        support_email="hello@nordichome.shop",
        support_phone="+44 20 7946 0321",
        website_url="https://nordichome.shop",
        return_address="19 Clerkenwell Green, London EC1R 0DP",
        category="Home & Desk",
        default_timezone="Europe/London",
        is_verified=True,
    )
    db.session.add_all([shop_sound, shop_stride, shop_oak, shop_nordic])
    db.session.flush()

    # Products
    prod_headphones = Product(
        shop_id=shop_sound.id,
        product_name="Wireless Headphones (Studio ANC)",
        category="Electronics",
        sku="SC-ANC-402",
        unit_price=149.00,
        description="Over-ear active noise cancelling wireless headphones with USB-C case.",
    )
    prod_keycaps = Product(
        shop_id=shop_sound.id,
        product_name="Clearance PBT Keycap Set",
        category="Accessories",
        sku="SC-KC-009",
        unit_price=24.00,
        description="Final-sale mechanical keyboard keycaps.",
    )
    prod_shoes = Product(
        shop_id=shop_stride.id,
        product_name="Running Shoes (TrailPro V3)",
        category="Footwear",
        sku="SG-TP3-42",
        unit_price=118.50,
        description="Cushioned trail running shoes with Vibram outsole.",
    )
    prod_backpack = Product(
        shop_id=shop_oak.id,
        product_name="Commuter Canvas Backpack (22L)",
        category="Bags & Travel",
        sku="OP-BP22-OLV",
        unit_price=89.00,
        description="Waxed canvas laptop backpack with padded 16-inch sleeve.",
    )
    prod_lamp = Product(
        shop_id=shop_nordic.id,
        product_name="Brushed Brass Task Lamp",
        category="Home & Desk",
        sku="ND-LMP-11",
        unit_price=135.00,
        description="Warm 2700K architectural desk lamp with rotary dimmer.",
    )
    db.session.add_all([prod_headphones, prod_keycaps, prod_shoes, prod_backpack, prod_lamp])
    db.session.flush()

    # Policies
    pol_sound_default = ReturnPolicy(
        shop_id=shop_sound.id,
        title="Electronics 7-Day Window",
        return_days=7,
        day_type="calendar",
        inclusive_deadline=True,
        timezone="Asia/Kolkata",
        conditions="Device must be reset, scratch-free, and returned with original box, USB-C cable, and invoice.",
        refund_type="original_payment",
        requires_receipt=True,
        requires_original_packaging=True,
        requires_unused=True,
        restocking_fee_pct=0.0,
        is_default=True,
    )
    pol_sound_clearance = ReturnPolicy(
        shop_id=shop_sound.id,
        product_id=prod_keycaps.id,
        title="Clearance Accessories Final Sale",
        return_days=0,
        day_type="calendar",
        inclusive_deadline=True,
        timezone="Asia/Kolkata",
        conditions="Final sale clearance accessories are non-returnable unless defective on arrival.",
        refund_type="non_returnable",
        requires_receipt=True,
        requires_original_packaging=False,
        requires_unused=True,
        restocking_fee_pct=0.0,
        is_default=False,
    )
    pol_stride_default = ReturnPolicy(
        shop_id=shop_stride.id,
        title="Footwear 10-Day Fit Guarantee",
        return_days=10,
        day_type="calendar",
        inclusive_deadline=True,
        timezone="Asia/Kolkata",
        conditions="Soles must be clean (indoor try-on only), original shoebox and tags intact.",
        refund_type="original_payment",
        requires_receipt=True,
        requires_original_packaging=True,
        requires_unused=True,
        restocking_fee_pct=0.0,
        is_default=True,
    )
    pol_oak_default = ReturnPolicy(
        shop_id=shop_oak.id,
        title="Carry Gear 15-Day Standard Return",
        return_days=15,
        day_type="calendar",
        inclusive_deadline=True,
        timezone="America/New_York",
        conditions="Unworn with hangtags attached and dust bag included. 5% restocking fee only on missing dust bags.",
        refund_type="original_payment",
        requires_receipt=True,
        requires_original_packaging=True,
        requires_unused=True,
        restocking_fee_pct=0.0,
        is_default=True,
    )
    pol_nordic_default = ReturnPolicy(
        shop_id=shop_nordic.id,
        title="Home Office 14-Business-Day Window",
        return_days=14,
        day_type="business",
        inclusive_deadline=True,
        timezone="Europe/London",
        conditions="Return within 14 working days (Mon-Fri). Protective foam and receipt required.",
        refund_type="original_payment",
        requires_receipt=True,
        requires_original_packaging=True,
        requires_unused=True,
        restocking_fee_pct=0.0,
        is_default=True,
    )
    db.session.add_all(
        [pol_sound_default, pol_sound_clearance, pol_stride_default, pol_oak_default, pol_nordic_default]
    )
    db.session.flush()

    def make_purchase(
        ref: str,
        user: User,
        shop: Shop,
        product: Product,
        policy: ReturnPolicy,
        days_ago: int,
        price: float,
        order_number: str,
        condition: str = "tags_attached",
        packaging: bool = True,
        tags: bool = True,
        damaged: bool = False,
        notes: str = "",
    ) -> Purchase:
        p_date = today - timedelta(days=days_ago)
        p = Purchase(
            reference_code=ref,
            user_id=user.id,
            shop_id=shop.id,
            product_id=product.id,
            purchase_date=p_date,
            quantity=1,
            price=price,
            currency="USD",
            order_number=order_number,
            notes=notes,
            item_condition=condition,
            has_original_packaging=packaging,
            tags_intact=tags,
            is_damaged_or_defective=damaged,
        )
        p.apply_policy_snapshot(policy)
        p.computed_deadline_date = calculate_deadline_date(
            p_date, p.snapshot_return_days, p.snapshot_day_type
        )
        db.session.add(p)
        return p

    # 1) Eligible (5 days left on 7-day window)
    p_headphones = make_purchase(
        "RW-2026-1001",
        customer,
        shop_sound,
        prod_headphones,
        pol_sound_default,
        days_ago=2,
        price=149.00,
        order_number="SC-90421",
        condition="opened_like_new",
        notes="Tested ANC indoors; kept foam insert and USB-C cable.",
    )
    # 2) Expiring soon (2 days left on 10-day window)
    p_shoes = make_purchase(
        "RW-2026-1002",
        customer,
        shop_stride,
        prod_shoes,
        pol_stride_default,
        days_ago=8,
        price=118.50,
        order_number="SG-44108",
        condition="tags_attached",
        notes="Tried on carpet; toe box feels slightly tight.",
    )
    # 3) Expired (15-day window closed 5 days ago)
    p_backpack = make_purchase(
        "RW-2026-1003",
        customer,
        shop_oak,
        prod_backpack,
        pol_oak_default,
        days_ago=20,
        price=89.00,
        order_number="OP-77312",
        condition="tags_attached",
        notes="Bought before travel trip; missed return cutoff.",
    )
    # 4) Business-day window + active return request
    p_lamp = make_purchase(
        "RW-2026-1004",
        customer,
        shop_nordic,
        prod_lamp,
        pol_nordic_default,
        days_ago=5,
        price=135.00,
        order_number="ND-55810",
        condition="damaged",
        damaged=True,
        notes="Rotary dimmer knob arrived loose inside box.",
    )
    # 5) Non-returnable clearance item
    p_keycaps = make_purchase(
        "RW-2026-1005",
        customer,
        shop_sound,
        prod_keycaps,
        pol_sound_clearance,
        days_ago=3,
        price=24.00,
        order_number="SC-90498",
        condition="unopened",
        notes="Final-sale accessory bundle.",
    )
    # 6) Second customer purchase for richer shop/admin views
    p_marcus_bag = make_purchase(
        "RW-2026-1006",
        customer_two,
        shop_oak,
        prod_backpack,
        pol_oak_default,
        days_ago=6,
        price=89.00,
        order_number="OP-78102",
        condition="tags_attached",
        notes="Gift duplicate — unopened tags.",
    )
    db.session.flush()

    # History entries for registered purchases
    for p in (p_headphones, p_shoes, p_backpack, p_lamp, p_keycaps, p_marcus_bag):
        db.session.add(
            ReturnHistory(
                purchase_id=p.id,
                actor_id=p.user_id,
                action="purchase_registered",
                details=(
                    f"Registered {p.product.product_name} from {p.shop.shop_name} with locked "
                    f"{p.snapshot_return_days}-day ({p.snapshot_day_type}) policy snapshot."
                ),
                action_date=datetime.now(timezone.utc) - timedelta(days=2),
            )
        )

    # Sample active return request for Brass Lamp
    lamp_report = evaluate_eligibility(p_lamp)
    req_lamp = ReturnRequest(
        ticket_code="RET-2026-4012",
        purchase_id=p_lamp.id,
        user_id=customer.id,
        shop_id=shop_nordic.id,
        reason="damaged_in_transit",
        description="The brass rotary dimmer shaft wobbles and flickers when turned past 50%.",
        requested_resolution="original_payment",
        status="under_review",
        eligibility_snapshot_json=json.dumps(lamp_report.to_dict()),
        shop_notes="Quality team reviewing hardware defect note; prepaid label queued.",
        reviewed_by=owner_nordic.id,
        reviewed_at=datetime.now(timezone.utc) - timedelta(hours=6),
        refund_amount=135.00,
    )
    # Approved/refunded historical request for Marcus
    marcus_report = evaluate_eligibility(p_marcus_bag)
    req_marcus = ReturnRequest(
        ticket_code="RET-2026-4015",
        purchase_id=p_marcus_bag.id,
        user_id=customer_two.id,
        shop_id=shop_oak.id,
        reason="changed_mind",
        description="Received a duplicate backpack as a birthday gift; tags still sealed.",
        requested_resolution="original_payment",
        status="approved",
        eligibility_snapshot_json=json.dumps(marcus_report.to_dict()),
        shop_notes="Approved under 15-day carry gear policy. Drop off with attached RMA.",
        reviewed_by=owner_oak.id,
        reviewed_at=datetime.now(timezone.utc) - timedelta(days=1),
        refund_amount=89.00,
    )
    db.session.add_all([req_lamp, req_marcus])
    db.session.flush()

    db.session.add_all(
        [
            ReturnHistory(
                purchase_id=p_lamp.id,
                return_request_id=req_lamp.id,
                actor_id=customer.id,
                action="return_submitted",
                details="Submitted return ticket RET-2026-4012 (Arrived damaged).",
                action_date=datetime.now(timezone.utc) - timedelta(days=1),
            ),
            ReturnHistory(
                purchase_id=p_lamp.id,
                return_request_id=req_lamp.id,
                actor_id=owner_nordic.id,
                action="return_under_review",
                details="Nordic Desk & Home moved ticket RET-2026-4012 to Under Review.",
                action_date=datetime.now(timezone.utc) - timedelta(hours=6),
            ),
            ReturnHistory(
                purchase_id=p_marcus_bag.id,
                return_request_id=req_marcus.id,
                actor_id=customer_two.id,
                action="return_submitted",
                details="Submitted return ticket RET-2026-4015 (Changed mind).",
                action_date=datetime.now(timezone.utc) - timedelta(days=2),
            ),
            ReturnHistory(
                purchase_id=p_marcus_bag.id,
                return_request_id=req_marcus.id,
                actor_id=owner_oak.id,
                action="return_approved",
                details="Oak & Pack Carry Co. approved refund of $89.00.",
                action_date=datetime.now(timezone.utc) - timedelta(days=1),
            ),
        ]
    )

    # Initial notifications
    db.session.add_all(
        [
            Notification(
                user_id=customer.id,
                purchase_id=p_shoes.id,
                category="deadline_warning",
                title="Return window closing soon: Running Shoes (TrailPro V3)",
                message="Your 10-day StrideGear Athletics window closes in 2 days. Check fit & tags before cutoff.",
                link_url=f"/customer/purchase/{p_shoes.id}",
                is_read=False,
            ),
            Notification(
                user_id=customer.id,
                purchase_id=p_lamp.id,
                return_request_id=req_lamp.id,
                category="return_update",
                title="Ticket RET-2026-4012 is under review",
                message="Nordic Desk & Home is reviewing your damaged-item return for Brushed Brass Task Lamp.",
                link_url=f"/returns/details/{req_lamp.id}",
                is_read=False,
            ),
            Notification(
                user_id=owner_nordic.id,
                purchase_id=p_lamp.id,
                return_request_id=req_lamp.id,
                category="shop_alert",
                title="New return request RET-2026-4012",
                message="Ananya Sharma requested a return for Brushed Brass Task Lamp ($135.00).",
                link_url="/shop/return-requests",
                is_read=False,
            ),
        ]
    )

    db.session.commit()
