"""Seller return-policy lookup, creation, editing, and custom-seller onboarding."""

from __future__ import annotations

from datetime import date

from extensions import db
from models.product import Product
from models.return_policy import ReturnPolicy
from models.shop import Shop
from services.deadline_service import calculate_deadline_date


def resolve_applicable_policy(shop: Shop, product: Product | None = None) -> ReturnPolicy | None:
    """Select the highest-priority active policy: product-specific -> category -> shop default."""
    active_policies = [p for p in shop.policies if p.is_active]
    if not active_policies:
        return None

    if product is not None:
        for policy in active_policies:
            if policy.product_id == product.id:
                return policy
        prod_cat = (product.category or "").strip().lower()
        if prod_cat:
            for policy in active_policies:
                if (
                    policy.product_id is None
                    and policy.category_scope
                    and policy.category_scope.strip().lower() == prod_cat
                ):
                    return policy

    for policy in active_policies:
        if policy.product_id is None and policy.is_default:
            return policy

    for policy in active_policies:
        if policy.product_id is None:
            return policy

    return active_policies[0]


def create_policy(
    shop: Shop,
    title: str,
    return_days: int,
    day_type: str = "calendar",
    inclusive_deadline: bool = True,
    timezone_name: str | None = None,
    conditions: str = "",
    refund_type: str = "original_payment",
    requires_receipt: bool = True,
    requires_original_packaging: bool = True,
    requires_unused: bool = True,
    restocking_fee_pct: float = 0.0,
    product_id: int | None = None,
    category_scope: str | None = None,
    is_default: bool = False,
) -> ReturnPolicy:
    """Create a new return policy for a shop, enforcing single default shop-wide policy."""
    if is_default and product_id is None:
        ReturnPolicy.query.filter_by(shop_id=shop.id, product_id=None, is_default=True).update(
            {"is_default": False}
        )

    policy = ReturnPolicy(
        shop_id=shop.id,
        product_id=product_id,
        title=title.strip(),
        category_scope=category_scope.strip() if category_scope else None,
        return_days=max(0, int(return_days)),
        day_type="business" if day_type == "business" else "calendar",
        inclusive_deadline=bool(inclusive_deadline),
        timezone=(timezone_name or shop.default_timezone or "Asia/Kolkata").strip(),
        conditions=(
            conditions.strip()
            or "Item must be unused with original tags and packaging intact."
        ),
        refund_type=refund_type,
        requires_receipt=bool(requires_receipt),
        requires_original_packaging=bool(requires_original_packaging),
        requires_unused=bool(requires_unused),
        restocking_fee_pct=max(0.0, min(100.0, float(restocking_fee_pct or 0.0))),
        is_default=bool(is_default),
        is_active=True,
        version=1,
    )
    db.session.add(policy)
    return policy


def update_policy(policy: ReturnPolicy, **fields) -> ReturnPolicy:
    """Update policy metadata and bump version without touching existing purchase snapshots."""
    is_default = bool(fields.get("is_default", policy.is_default))
    product_id = fields.get("product_id", policy.product_id)

    if is_default and product_id is None:
        ReturnPolicy.query.filter(
            ReturnPolicy.shop_id == policy.shop_id,
            ReturnPolicy.product_id.is_(None),
            ReturnPolicy.id != policy.id,
        ).update({"is_default": False})

    policy.title = str(fields.get("title", policy.title)).strip()
    policy.product_id = product_id
    policy.category_scope = (
        str(fields["category_scope"]).strip() if fields.get("category_scope") else None
    )
    policy.return_days = max(0, int(fields.get("return_days", policy.return_days)))
    policy.day_type = (
        "business" if fields.get("day_type", policy.day_type) == "business" else "calendar"
    )
    policy.inclusive_deadline = bool(
        fields.get("inclusive_deadline", policy.inclusive_deadline)
    )
    policy.timezone = str(fields.get("timezone", policy.timezone)).strip()
    policy.conditions = str(fields.get("conditions", policy.conditions)).strip()
    policy.refund_type = str(fields.get("refund_type", policy.refund_type)).strip()
    policy.requires_receipt = bool(
        fields.get("requires_receipt", policy.requires_receipt)
    )
    policy.requires_original_packaging = bool(
        fields.get("requires_original_packaging", policy.requires_original_packaging)
    )
    policy.requires_unused = bool(fields.get("requires_unused", policy.requires_unused))
    policy.restocking_fee_pct = max(
        0.0,
        min(100.0, float(fields.get("restocking_fee_pct", policy.restocking_fee_pct))),
    )
    policy.is_default = is_default
    policy.is_active = bool(fields.get("is_active", policy.is_active))
    policy.version = (policy.version or 1) + 1
    return policy


def ensure_custom_shop_product_policy(
    seller_name: str,
    product_name: str,
    category: str,
    unit_price: float,
    return_days: int,
    day_type: str = "calendar",
    inclusive_deadline: bool = True,
    timezone_name: str = "Asia/Kolkata",
    refund_type: str = "original_payment",
    conditions: str = "",
) -> tuple[Shop, Product, ReturnPolicy]:
    """Find or create an unverified directory seller, product, and policy for manual receipts."""
    cleaned_seller = seller_name.strip()
    shop = Shop.query.filter(db.func.lower(Shop.shop_name) == cleaned_seller.lower()).first()
    if shop is None:
        shop = Shop(
            owner_id=None,
            shop_name=cleaned_seller,
            contact="Customer-recorded external seller",
            category=category or "General Retail",
            default_timezone=timezone_name or "Asia/Kolkata",
            is_verified=False,
            is_active=True,
        )
        db.session.add(shop)
        db.session.flush()

    cleaned_product = product_name.strip()
    product = Product.query.filter(
        Product.shop_id == shop.id,
        db.func.lower(Product.product_name) == cleaned_product.lower(),
    ).first()
    if product is None:
        product = Product(
            shop_id=shop.id,
            product_name=cleaned_product,
            category=category or "General Retail",
            unit_price=float(unit_price or 0.0),
            is_active=True,
        )
        db.session.add(product)
        db.session.flush()

    policy = ReturnPolicy(
        shop_id=shop.id,
        product_id=product.id if not shop.is_verified else None,
        title=f"{cleaned_seller} {return_days}-Day Return Terms",
        return_days=max(0, int(return_days)),
        day_type="business" if day_type == "business" else "calendar",
        inclusive_deadline=bool(inclusive_deadline),
        timezone=timezone_name or shop.default_timezone or "Asia/Kolkata",
        conditions=(
            conditions.strip()
            or "Original invoice/order ID required; keep original packaging and tags intact."
        ),
        refund_type=refund_type or "original_payment",
        requires_receipt=True,
        requires_original_packaging=True,
        requires_unused=True,
        restocking_fee_pct=0.0,
        is_default=(shop.default_policy is None),
        is_active=True,
    )
    db.session.add(policy)
    db.session.flush()
    return shop, product, policy


def compute_snapshot_deadline(purchase, purchase_date: date | None = None) -> date:
    """Compute and return the purchase's deadline date strictly from its snapshot fields."""
    target_date = purchase_date or purchase.purchase_date
    return calculate_deadline_date(
        purchase_date=target_date,
        return_days=purchase.snapshot_return_days,
        day_type=purchase.snapshot_day_type,
    )



def count_active_shop_policies(shop_id: int) -> int:
    """Count currently active return policies configured for a seller shop."""
    return ReturnPolicy.query.filter_by(shop_id=shop_id, is_active=True).count()


def get_policy_adoption_summary() -> dict:
    """Aggregate active, default, and SKU-scoped return policies platform-wide."""
    active = ReturnPolicy.query.filter_by(is_active=True).all()
    return {
        "total": ReturnPolicy.query.count(),
        "active": len(active),
        "default_policies": sum(1 for p in active if p.is_default),
        "product_specific": sum(1 for p in active if p.product_id is not None),
    }



def validate_policy_parameters(return_days: int, day_type: str, refund_type: str, restocking_fee_pct: float = 0.0) -> tuple[bool, str]:
    """Validate return days (0..365), day_type, refund_type, and fee bounds."""
    if return_days < 0 or return_days > 365:
        return False, "Return window days must be between 0 and 365."
    if day_type not in ("calendar", "business"):
        return False, "Day type must be calendar or business."
    if refund_type not in ("original_payment", "store_credit", "exchange_only", "non_returnable"):
        return False, "Unsupported refund type."
    if restocking_fee_pct < 0.0 or restocking_fee_pct > 100.0:
        return False, "Restocking fee percentage must be between 0 and 100."
    return True, ""



def list_shop_policies_sorted(shop_id: int) -> list[ReturnPolicy]:
    """List shop policies sorted by default flag, active state, and newest version."""
    return (
        ReturnPolicy.query.filter_by(shop_id=shop_id)
        .order_by(ReturnPolicy.is_default.desc(), ReturnPolicy.is_active.desc(), ReturnPolicy.version.desc())
        .all()
    )



def summarize_shop_catalog(shop_id: int) -> dict[str, int]:
    """Return active vs archived catalog product breakdown for a merchant shop ID."""
    total = Product.query.filter_by(shop_id=shop_id).count()
    active = Product.query.filter_by(shop_id=shop_id, is_active=True).count()
    return {"shop_id": shop_id, "total_products": total, "active_products": active, "inactive_products": max(0, total - active)}
