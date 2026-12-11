"""Shop owner portal routes: storefront profile, products, policies, and return review queue."""

from __future__ import annotations

from datetime import datetime, timezone

from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user

from extensions import db
from models.product import Product
from models.purchase import Purchase
from models.return_policy import DAY_TYPES, REFUND_TYPES, ReturnPolicy
from models.return_request import ReturnRequest
from models.shop import Shop
from services.eligibility_service import get_shop_request_breakdown, summarize_refund_payouts
from services.notification_service import create_notification, record_history
from services.policy_service import create_policy, summarize_shop_catalog, update_policy
from utils.decorators import role_required
from utils.helpers import CATEGORY_CHOICES, TIMEZONE_CHOICES
from utils.validators import is_valid_timezone, parse_non_negative_float, parse_positive_int

shop_bp = Blueprint("shop", __name__, url_prefix="/shop")


def _get_or_create_owner_shop() -> Shop:
    shop = Shop.query.filter_by(owner_id=current_user.id).first()
    if shop is None:
        shop = Shop(
            owner_id=current_user.id,
            shop_name=f"{current_user.name}'s Store",
            contact=current_user.email,
            support_email=current_user.email,
            category="General Retail",
            default_timezone=current_user.timezone or "Asia/Kolkata",
            is_verified=True,
        )
        db.session.add(shop)
        db.session.flush()
        create_policy(
            shop=shop,
            title="Standard 7-Day Return Policy",
            return_days=7,
            is_default=True,
        )
        db.session.commit()
    return shop


@shop_bp.route("/dashboard")
@role_required("shop_owner")
def dashboard():
    shop = _get_or_create_owner_shop()
    products_count = Product.query.filter_by(shop_id=shop.id, is_active=True).count()
    policies_count = ReturnPolicy.query.filter_by(shop_id=shop.id, is_active=True).count()
    purchases_count = Purchase.query.filter_by(shop_id=shop.id).count()

    open_requests = (
        ReturnRequest.query.filter(
            ReturnRequest.shop_id == shop.id,
            ReturnRequest.status.in_(["pending", "under_review"]),
        )
        .order_by(ReturnRequest.created_at.desc())
        .all()
    )
    all_requests_count = ReturnRequest.query.filter_by(shop_id=shop.id).count()
    approved_count = ReturnRequest.query.filter(
        ReturnRequest.shop_id == shop.id,
        ReturnRequest.status.in_(["approved", "refunded"]),
    ).count()

    return render_template(
        "shop/dashboard.html",
        shop=shop,
        products_count=products_count,
        policies_count=policies_count,
        purchases_count=purchases_count,
        open_requests=open_requests,
        all_requests_count=all_requests_count,
        approved_count=approved_count,
    )


@shop_bp.route("/profile", methods=["GET", "POST"])
@role_required("shop_owner")
def shop_profile():
    shop = _get_or_create_owner_shop()
    if request.method == "POST":
        shop_name = (request.form.get("shop_name") or "").strip()
        contact = (request.form.get("contact") or "").strip()
        support_email = (request.form.get("support_email") or "").strip()
        support_phone = (request.form.get("support_phone") or "").strip()
        website_url = (request.form.get("website_url") or "").strip()
        return_address = (request.form.get("return_address") or "").strip()
        category = (request.form.get("category") or shop.category).strip()
        tz_name = (request.form.get("default_timezone") or shop.default_timezone).strip()

        if len(shop_name) < 2 or len(contact) < 3:
            flash("Shop name and contact info are required.", "danger")
            return render_template(
                "shop/shop_profile.html",
                shop=shop,
                categories=CATEGORY_CHOICES,
                timezones=TIMEZONE_CHOICES,
            ), 400

        shop.shop_name = shop_name
        shop.contact = contact
        shop.support_email = support_email or None
        shop.support_phone = support_phone or None
        shop.website_url = website_url or None
        shop.return_address = return_address or None
        shop.category = category
        if is_valid_timezone(tz_name):
            shop.default_timezone = tz_name
        db.session.commit()
        flash("Shop profile updated.", "success")
        return redirect(url_for("shop.shop_profile"))

    return render_template(
        "shop/shop_profile.html",
        shop=shop,
        categories=CATEGORY_CHOICES,
        timezones=TIMEZONE_CHOICES,
    )


@shop_bp.route("/products")
@role_required("shop_owner")
def products():
    shop = _get_or_create_owner_shop()
    items = (
        Product.query.filter_by(shop_id=shop.id)
        .order_by(Product.is_active.desc(), Product.created_at.desc())
        .all()
    )
    return render_template("shop/products.html", shop=shop, products=items)


@shop_bp.route("/products/add", methods=["GET", "POST"])
@role_required("shop_owner")
def add_product():
    shop = _get_or_create_owner_shop()
    if request.method == "POST":
        product_name = (request.form.get("product_name") or "").strip()
        category = (request.form.get("category") or shop.category).strip()
        sku = (request.form.get("sku") or "").strip()
        unit_price = parse_non_negative_float(request.form.get("unit_price"), default=0.0)
        description = (request.form.get("description") or "").strip()

        if len(product_name) < 2:
            flash("Product name must be at least 2 characters.", "danger")
            return render_template(
                "shop/add_product.html",
                shop=shop,
                categories=CATEGORY_CHOICES,
                form_data=request.form,
            ), 400

        product = Product(
            shop_id=shop.id,
            product_name=product_name,
            category=category,
            sku=sku or None,
            unit_price=unit_price if unit_price is not None else 0.0,
            description=description or None,
            is_active=True,
        )
        db.session.add(product)
        db.session.commit()
        flash(f"Product '{product.product_name}' added to catalog.", "success")
        return redirect(url_for("shop.products"))

    return render_template(
        "shop/add_product.html",
        shop=shop,
        categories=CATEGORY_CHOICES,
        form_data={},
    )


@shop_bp.route("/products/<int:product_id>/toggle", methods=["POST"])
@role_required("shop_owner")
def toggle_product(product_id: int):
    shop = _get_or_create_owner_shop()
    product = db.session.get(Product, product_id)
    if product is None or product.shop_id != shop.id:
        abort(404)
    product.is_active = not product.is_active
    db.session.commit()
    flash(
        f"{product.product_name} marked {'active' if product.is_active else 'inactive'}.",
        "info",
    )
    return redirect(url_for("shop.products"))


@shop_bp.route("/policies")
@role_required("shop_owner")
def policies():
    shop = _get_or_create_owner_shop()
    items = (
        ReturnPolicy.query.filter_by(shop_id=shop.id)
        .order_by(ReturnPolicy.is_default.desc(), ReturnPolicy.is_active.desc(), ReturnPolicy.updated_at.desc())
        .all()
    )
    return render_template("shop/policies.html", shop=shop, policies=items)


def _extract_policy_form_fields(shop: Shop) -> dict:
    """Parse common return policy form fields with shop defaults."""
    return {
        "title": (request.form.get("title") or "").strip(),
        "return_days": parse_positive_int(request.form.get("return_days")),
        "day_type": (request.form.get("day_type") or "calendar").strip(),
        "inclusive": request.form.get("inclusive_deadline") == "on",
        "tz_name": (request.form.get("timezone") or shop.default_timezone).strip(),
        "conditions": (request.form.get("conditions") or "").strip(),
        "refund_type": (request.form.get("refund_type") or "original_payment").strip(),
        "product_id_raw": parse_positive_int(request.form.get("product_id")),
        "category_scope": (request.form.get("category_scope") or "").strip(),
        "restocking_fee": parse_non_negative_float(request.form.get("restocking_fee_pct"), default=0.0),
        "requires_receipt": request.form.get("requires_receipt") == "on",
        "requires_packaging": request.form.get("requires_original_packaging") == "on",
        "requires_unused": request.form.get("requires_unused") == "on",
        "is_default": request.form.get("is_default") == "on",
    }


def _resolve_shop_product_id(shop: Shop, product_id_raw: int | None) -> int | None:
    if not product_id_raw:
        return None
    prod = db.session.get(Product, product_id_raw)
    return prod.id if (prod and prod.shop_id == shop.id) else None


def _build_policy_kwargs(shop: Shop, fields: dict, fallback_refund: str | None = None) -> dict:
    """Build validated keyword payload shared by add_policy and edit_policy."""
    target_product_id = _resolve_shop_product_id(shop, fields["product_id_raw"])
    tz_val = fields["tz_name"] if is_valid_timezone(fields["tz_name"]) else shop.default_timezone
    refund_val = fields["refund_type"] if fields["refund_type"] in dict(REFUND_TYPES) else (fallback_refund or "original_payment")
    return {
        "title": fields["title"],
        "return_days": fields["return_days"],
        "day_type": fields["day_type"],
        "inclusive_deadline": fields["inclusive"],
        "conditions": fields["conditions"],
        "refund_type": refund_val,
        "requires_receipt": fields["requires_receipt"],
        "requires_original_packaging": fields["requires_packaging"],
        "requires_unused": fields["requires_unused"],
        "restocking_fee_pct": fields["restocking_fee"] or 0.0,
        "product_id": target_product_id,
        "category_scope": fields["category_scope"] or None,
        "is_default": fields["is_default"] and target_product_id is None,
        "_tz": tz_val,
    }


def _render_policy_view(template_name: str, status_code: int = 200, **ctx):
    rendered = render_template(
        template_name,
        refund_types=REFUND_TYPES,
        day_types=DAY_TYPES,
        categories=CATEGORY_CHOICES,
        timezones=TIMEZONE_CHOICES,
        **ctx,
    )
    return (rendered, status_code) if status_code != 200 else rendered


@shop_bp.route("/policies/add", methods=["GET", "POST"])
@role_required("shop_owner")
def add_policy():
    shop = _get_or_create_owner_shop()
    products = Product.query.filter_by(shop_id=shop.id, is_active=True).all()

    if request.method == "POST":
        f = _extract_policy_form_fields(shop)
        errors = []
        if len(f["title"]) < 3:
            errors.append("Policy title must be at least 3 characters.")
        if f["return_days"] is None:
            errors.append("Return period must be 0 or more days.")
        if f["refund_type"] not in dict(REFUND_TYPES):
            errors.append("Select a valid refund type.")
        if errors:
            for msg in errors:
                flash(msg, "danger")
            return _render_policy_view("shop/add_policy.html", status_code=400, shop=shop, products=products, form_data=request.form)

        kwargs = _build_policy_kwargs(shop, f)
        tz_name = kwargs.pop("_tz")
        create_policy(shop=shop, timezone_name=tz_name, **kwargs)
        db.session.commit()
        flash("Return policy published for future purchases.", "success")
        return redirect(url_for("shop.policies"))

    return _render_policy_view("shop/add_policy.html", shop=shop, products=products, form_data={})


@shop_bp.route("/policies/<int:policy_id>/edit", methods=["GET", "POST"])
@role_required("shop_owner")
def edit_policy(policy_id: int):
    shop = _get_or_create_owner_shop()
    policy = db.session.get(ReturnPolicy, policy_id)
    if policy is None or policy.shop_id != shop.id:
        abort(404)

    products = Product.query.filter_by(shop_id=shop.id, is_active=True).all()

    if request.method == "POST":
        f = _extract_policy_form_fields(shop)
        is_active = request.form.get("is_active") == "on"

        if len(f["title"]) < 3 or f["return_days"] is None:
            flash("Valid policy title and return days are required.", "danger")
            return _render_policy_view("shop/edit_policy.html", status_code=400, shop=shop, policy=policy, products=products)

        kwargs = _build_policy_kwargs(shop, f, fallback_refund=policy.refund_type)
        tz_name = kwargs.pop("_tz")
        update_policy(policy, timezone=tz_name, is_active=is_active, **kwargs)
        db.session.commit()
        flash(
            f"Updated '{policy.title}' (v{policy.version}). Existing customer purchase snapshots remain untouched.",
            "success",
        )
        return redirect(url_for("shop.policies"))

    return _render_policy_view("shop/edit_policy.html", shop=shop, policy=policy, products=products)


@shop_bp.route("/return-requests")
@role_required("shop_owner")
def return_requests():
    shop = _get_or_create_owner_shop()
    status_filter = (request.args.get("status") or "all").strip().lower()
    query = ReturnRequest.query.filter_by(shop_id=shop.id)
    if status_filter != "all":
        query = query.filter_by(status=status_filter)
    requests_list = query.order_by(ReturnRequest.created_at.desc()).all()
    return render_template(
        "shop/return_requests.html",
        shop=shop,
        requests_list=requests_list,
        status_filter=status_filter,
    )


@shop_bp.route("/return-requests/<int:request_id>/review", methods=["POST"])
@role_required("shop_owner")
def review_return_request(request_id: int):
    shop = _get_or_create_owner_shop()
    ticket = db.session.get(ReturnRequest, request_id)
    if ticket is None or ticket.shop_id != shop.id:
        abort(404)

    new_status = (request.form.get("status") or "").strip().lower()
    shop_notes = (request.form.get("shop_notes") or "").strip()
    refund_amount = parse_non_negative_float(request.form.get("refund_amount"))

    allowed_transitions = {"under_review", "approved", "rejected", "refunded"}
    if new_status not in allowed_transitions:
        flash("Invalid review status chosen.", "danger")
        return redirect(url_for("shop.return_requests"))

    ticket.status = new_status
    ticket.shop_notes = shop_notes or ticket.shop_notes
    ticket.reviewed_by = current_user.id
    ticket.reviewed_at = datetime.now(timezone.utc)
    if refund_amount is not None:
        ticket.refund_amount = refund_amount

    record_history(
        purchase_id=ticket.purchase_id,
        return_request_id=ticket.id,
        actor_id=current_user.id,
        action=f"return_{new_status}",
        details=(
            f"{shop.shop_name} marked ticket {ticket.ticket_code} as "
            f"{new_status.replace('_', ' ').title()}."
            + (f" Note: {shop_notes}" if shop_notes else "")
        ),
    )

    create_notification(
        user_id=ticket.user_id,
        purchase_id=ticket.purchase_id,
        return_request_id=ticket.id,
        category="return_update",
        title=f"Return {ticket.ticket_code}: {new_status.replace('_', ' ').title()}",
        message=(
            f"{shop.shop_name} updated your return request for "
            f"{ticket.purchase.product.product_name} to {new_status.replace('_', ' ')}."
            + (f" Message: {shop_notes}" if shop_notes else "")
        ),
        link_url=url_for("returns.request_details", request_id=ticket.id),
    )

    db.session.commit()
    flash(f"Ticket {ticket.ticket_code} updated to {new_status.replace('_', ' ')}.", "success")
    return redirect(url_for("shop.return_requests"))



@shop_bp.route("/api/overview")
@role_required("shop_owner")
def shop_overview_api():
    """Return merchant storefront metrics over JSON."""
    shop = _get_or_create_owner_shop()
    return jsonify(
        {
            "shop_id": shop.id,
            "shop_name": shop.shop_name,
            "products": Product.query.filter_by(shop_id=shop.id, is_active=True).count(),
            "policies": ReturnPolicy.query.filter_by(shop_id=shop.id, is_active=True).count(),
            "pending_requests": ReturnRequest.query.filter_by(shop_id=shop.id, status="pending").count(),
        }
    )



@shop_bp.route("/api/policies")
@role_required("shop_owner")
def shop_policies_api():
    """Return active and archived policies owned by the signed-in merchant."""
    shop = _get_or_create_owner_shop()
    items = ReturnPolicy.query.filter_by(shop_id=shop.id).order_by(ReturnPolicy.is_default.desc()).all()
    return jsonify(
        {
            "count": len(items),
            "policies": [
                {
                    "id": pol.id,
                    "title": pol.title,
                    "return_days": pol.return_days,
                    "day_type": pol.day_type,
                    "version": pol.version,
                    "is_default": pol.is_default,
                    "is_active": pol.is_active,
                }
                for pol in items
            ],
        }
    )



@shop_bp.route("/api/requests-summary")
@role_required("shop_owner")
def shop_requests_summary_api():
    """Return JSON return-ticket status counts scoped to the merchant shop."""
    shop = _get_or_create_owner_shop()
    reqs = ReturnRequest.query.filter_by(shop_id=shop.id).all()
    return jsonify({"shop_id": shop.id, "total": len(reqs), "by_status": get_shop_request_breakdown(reqs)})



@shop_bp.route("/api/catalog")
@role_required("shop_owner")
def shop_catalog_api():
    """Return active storefront products and catalog counts as JSON."""
    shop = _get_or_create_owner_shop()
    products_list = Product.query.filter_by(shop_id=shop.id).order_by(Product.product_name.asc()).all()
    payload = summarize_shop_catalog(shop.id)
    payload["products"] = [
        {"id": p.id, "product_name": p.product_name, "category": p.category, "sku": p.sku, "unit_price": p.unit_price, "is_active": p.is_active}
        for p in products_list
    ]
    return jsonify(payload)



@shop_bp.route("/api/refund-metrics")
@role_required("shop_owner")
def shop_refund_metrics_api():
    """Return payout metrics and approval ratio JSON for the merchant storefront."""
    shop = _get_or_create_owner_shop()
    reqs = ReturnRequest.query.filter_by(shop_id=shop.id).all()
    metrics = summarize_refund_payouts(reqs)
    metrics["shop_id"] = shop.id
    return jsonify(metrics)
