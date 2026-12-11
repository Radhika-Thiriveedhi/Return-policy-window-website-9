"""Customer portal routes: dashboard, purchases, policy checks, history, notifications, and profile."""

from __future__ import annotations

from datetime import date

from flask import Blueprint, current_app, flash, jsonify, redirect, render_template, request, send_file, url_for
from flask_login import current_user

from extensions import db
from models.notification import Notification
from models.product import Product
from models.purchase import ITEM_CONDITIONS, Purchase
from models.return_request import ReturnHistory
from models.shop import Shop
from services.deadline_service import calculate_deadline_date
from services.eligibility_service import compute_buyer_protection_score, evaluate_eligibility, summarize_purchase_windows
from services.invoice_service import build_eligibility_pdf, remove_uploaded_file, save_uploaded_file
from services.notification_service import build_customer_digest_items, get_notification_summary, record_history, sync_customer_deadline_notifications
from services.policy_service import (
    compute_snapshot_deadline,
    ensure_custom_shop_product_policy,
    resolve_applicable_policy,
)
from utils.decorators import role_required
from utils.helpers import CATEGORY_CHOICES, CURRENCY_SYMBOLS, TIMEZONE_CHOICES, generate_reference_code
from utils.validators import (
    is_valid_timezone,
    parse_iso_date,
    parse_non_negative_float,
    parse_positive_int,
    validate_password_strength,
)

customer_bp = Blueprint("customer", __name__, url_prefix="/customer")


def _owned_purchase_or_404(purchase_id: int) -> Purchase:
    purchase = db.session.get(Purchase, purchase_id)
    if purchase is None:
        from flask import abort

        abort(404)
    if purchase.user_id != current_user.id:
        from flask import abort

        abort(403)
    return purchase


@customer_bp.route("/dashboard")
@role_required("customer")
def dashboard():
    sync_customer_deadline_notifications(current_user)
    purchases = (
        Purchase.query.filter_by(user_id=current_user.id)
        .order_by(Purchase.computed_deadline_date.asc(), Purchase.created_at.desc())
        .all()
    )

    items = []
    counts = {
        "total": len(purchases),
        "eligible": 0,
        "expiring_soon": 0,
        "expired": 0,
        "non_returnable": 0,
        "return_submitted": 0,
        "protected_value": 0.0,
    }

    for purchase in purchases:
        report = evaluate_eligibility(
            purchase, expiring_soon_days=current_user.alert_lead_days
        )
        items.append({"purchase": purchase, "report": report})
        if report.overall_status == "eligible":
            counts["eligible"] += 1
            counts["protected_value"] += purchase.total_amount
        elif report.overall_status == "expiring_soon":
            counts["expiring_soon"] += 1
            counts["protected_value"] += purchase.total_amount
        elif report.overall_status == "expired":
            counts["expired"] += 1
        elif report.overall_status == "non_returnable":
            counts["non_returnable"] += 1
        elif report.overall_status == "return_submitted":
            counts["return_submitted"] += 1
        elif report.overall_status == "action_needed":
            counts["eligible"] += 1
            counts["protected_value"] += purchase.total_amount

    urgent_items = [
        item for item in items if item["report"].overall_status == "expiring_soon"
    ]
    recent_history = (
        ReturnHistory.query.join(Purchase)
        .filter(Purchase.user_id == current_user.id)
        .order_by(ReturnHistory.action_date.desc())
        .limit(6)
        .all()
    )
    unread_notifs = (
        Notification.query.filter_by(user_id=current_user.id, is_read=False)
        .order_by(Notification.created_at.desc())
        .limit(4)
        .all()
    )

    return render_template(
        "customer/dashboard.html",
        items=items,
        urgent_items=urgent_items,
        counts=counts,
        recent_history=recent_history,
        unread_notifs=unread_notifs,
    )


@customer_bp.route("/my-purchases")
@role_required("customer")
def my_purchases():
    status_filter = (request.args.get("status") or "all").strip().lower()
    search_q = (request.args.get("q") or "").strip().lower()
    sort_by = (request.args.get("sort") or "deadline").strip().lower()

    purchases = Purchase.query.filter_by(user_id=current_user.id).all()
    enriched = []
    for p in purchases:
        report = evaluate_eligibility(p, expiring_soon_days=current_user.alert_lead_days)
        if status_filter != "all" and report.overall_status != status_filter:
            continue
        if search_q:
            haystack = " ".join(
                [
                    p.reference_code or "",
                    p.order_number or "",
                    p.product.product_name if p.product else "",
                    p.shop.shop_name if p.shop else "",
                ]
            ).lower()
            if search_q not in haystack:
                continue
        enriched.append({"purchase": p, "report": report})

    if sort_by == "recent":
        enriched.sort(key=lambda x: x["purchase"].purchase_date, reverse=True)
    elif sort_by == "amount":
        enriched.sort(key=lambda x: x["purchase"].total_amount, reverse=True)
    else:
        enriched.sort(
            key=lambda x: (
                0 if x["report"].deadline.is_within_window else 1,
                x["purchase"].computed_deadline_date,
            )
        )

    return render_template(
        "customer/my_purchases.html",
        items=enriched,
        status_filter=status_filter,
        search_q=request.args.get("q", ""),
        sort_by=sort_by,
    )


@customer_bp.route("/api/shop-data/<int:shop_id>")
@role_required("customer")
def shop_data_api(shop_id: int):
    shop = db.session.get(Shop, shop_id)
    if shop is None or not shop.is_active:
        return jsonify({"error": "Shop not found"}), 404

    products_payload = []
    for prod in sorted(shop.products, key=lambda x: x.product_name.lower()):
        if not prod.is_active:
            continue
        pol = resolve_applicable_policy(shop, prod)
        products_payload.append(
            {
                "id": prod.id,
                "name": prod.product_name,
                "category": prod.category,
                "unit_price": prod.unit_price,
                "policy": {
                    "title": pol.title if pol else "Standard Return Policy",
                    "return_days": pol.return_days if pol else 7,
                    "day_type": pol.day_type if pol else "calendar",
                    "inclusive_deadline": pol.inclusive_deadline if pol else True,
                    "timezone": pol.timezone if pol else shop.default_timezone,
                    "refund_type": pol.refund_type if pol else "original_payment",
                    "conditions": pol.conditions if pol else "",
                    "requires_receipt": pol.requires_receipt if pol else True,
                    "requires_original_packaging": (
                        pol.requires_original_packaging if pol else True
                    ),
                    "requires_unused": pol.requires_unused if pol else True,
                    "restocking_fee_pct": pol.restocking_fee_pct if pol else 0.0,
                },
            }
        )

    default_pol = shop.default_policy
    return jsonify(
        {
            "shop": {
                "id": shop.id,
                "name": shop.shop_name,
                "timezone": shop.default_timezone,
                "is_verified": shop.is_verified,
            },
            "default_policy": (
                {
                    "title": default_pol.title,
                    "return_days": default_pol.return_days,
                    "day_type": default_pol.day_type,
                    "inclusive_deadline": default_pol.inclusive_deadline,
                    "timezone": default_pol.timezone,
                    "refund_type": default_pol.refund_type,
                    "conditions": default_pol.conditions,
                }
                if default_pol
                else None
            ),
            "products": products_payload,
        }
    )


def _render_add_purchase_form(shops, form_data, status_code: int = 200):
    """Render add_purchase.html with consistent dropdown context and status."""
    rendered = render_template(
        "customer/add_purchase.html",
        shops=shops,
        conditions=ITEM_CONDITIONS,
        currencies=list(CURRENCY_SYMBOLS.keys()),
        categories=CATEGORY_CHOICES,
        timezones=TIMEZONE_CHOICES,
        form_data=form_data,
        today_iso=date.today().isoformat(),
    )
    return (rendered, status_code) if status_code != 200 else rendered


@customer_bp.route("/add-purchase", methods=["GET", "POST"])
@role_required("customer")
def add_purchase():
    shops = (
        Shop.query.filter_by(is_active=True)
        .order_by(Shop.is_verified.desc(), Shop.shop_name.asc())
        .all()
    )

    if request.method == "POST":
        seller_mode = (request.form.get("seller_mode") or "directory").strip()
        purchase_date = parse_iso_date(request.form.get("purchase_date"))
        quantity = parse_positive_int(request.form.get("quantity"), default=1)
        price = parse_non_negative_float(request.form.get("price"))
        currency = (request.form.get("currency") or "USD").strip().upper()
        order_number = (request.form.get("order_number") or "").strip()
        notes = (request.form.get("notes") or "").strip()
        item_condition = (request.form.get("item_condition") or "tags_attached").strip()
        has_original_packaging = request.form.get("has_original_packaging") == "on"
        tags_intact = request.form.get("tags_intact") == "on"
        is_damaged = request.form.get("is_damaged_or_defective") == "on"

        errors = []
        if purchase_date is None:
            errors.append("Please select a valid purchase date.")
        elif purchase_date > date.today():
            errors.append("Purchase date cannot be in the future.")
        if quantity is None or quantity < 1:
            errors.append("Quantity must be at least 1.")
        if price is None:
            errors.append("Please enter a valid item price.")
        if currency not in CURRENCY_SYMBOLS:
            currency = "USD"
        if item_condition not in dict(ITEM_CONDITIONS):
            item_condition = "tags_attached"

        selected_shop = None
        selected_product = None
        selected_policy = None

        if seller_mode == "custom":
            custom_seller = (request.form.get("custom_seller_name") or "").strip()
            custom_product = (request.form.get("custom_product_name") or "").strip()
            custom_category = (request.form.get("custom_category") or "General Retail").strip()
            custom_days = parse_positive_int(request.form.get("custom_return_days"), default=None)
            custom_day_type = (request.form.get("custom_day_type") or "calendar").strip()
            custom_inclusive = request.form.get("custom_inclusive_deadline", "on") == "on"
            custom_tz = (request.form.get("custom_timezone") or current_user.timezone).strip()
            custom_refund = (request.form.get("custom_refund_type") or "original_payment").strip()
            custom_conditions = (request.form.get("custom_conditions") or "").strip()

            if len(custom_seller) < 2:
                errors.append("Please enter the seller or store name.")
            if len(custom_product) < 2:
                errors.append("Please enter the product name.")
            if custom_days is None:
                errors.append("Please specify the seller's return period in days (0 or higher).")
            if not is_valid_timezone(custom_tz):
                custom_tz = current_user.timezone
        else:
            shop_id = parse_positive_int(request.form.get("shop_id"))
            product_id = parse_positive_int(request.form.get("product_id"))
            selected_shop = db.session.get(Shop, shop_id) if shop_id else None
            selected_product = db.session.get(Product, product_id) if product_id else None
            if selected_shop is None:
                errors.append("Please choose a seller from the directory or switch to custom seller.")
            elif selected_product is None or selected_product.shop_id != selected_shop.id:
                errors.append("Please select a product belonging to the chosen seller.")

        invoice_file = request.files.get("invoice_file")
        photo_file = request.files.get("product_photo")
        if invoice_file and invoice_file.filename:
            invoice_saved = save_uploaded_file(
                invoice_file,
                current_app.config["INVOICE_UPLOAD_FOLDER"],
                current_app.config["ALLOWED_INVOICE_EXTENSIONS"],
                prefix="inv",
            )
            if invoice_saved is None:
                errors.append("Invoice must be PDF, PNG, JPG, or WEBP.")
        else:
            invoice_saved = None

        if photo_file and photo_file.filename:
            photo_saved = save_uploaded_file(
                photo_file,
                current_app.config["PHOTO_UPLOAD_FOLDER"],
                current_app.config["ALLOWED_IMAGE_EXTENSIONS"],
                prefix="prod",
            )
            if photo_saved is None:
                errors.append("Product photograph must be PNG, JPG, or WEBP.")
        else:
            photo_saved = None

        if errors:
            # Clean up any partial file writes on validation failure
            remove_uploaded_file(current_app.config["INVOICE_UPLOAD_FOLDER"], invoice_saved)
            remove_uploaded_file(current_app.config["PHOTO_UPLOAD_FOLDER"], photo_saved)
            for msg in errors:
                flash(msg, "danger")
            return _render_add_purchase_form(shops, request.form, status_code=400)

        if seller_mode == "custom":
            selected_shop, selected_product, selected_policy = ensure_custom_shop_product_policy(
                seller_name=request.form["custom_seller_name"],
                product_name=request.form["custom_product_name"],
                category=request.form.get("custom_category") or "General Retail",
                unit_price=price or 0.0,
                return_days=int(request.form.get("custom_return_days") or 7),
                day_type=request.form.get("custom_day_type") or "calendar",
                inclusive_deadline=request.form.get("custom_inclusive_deadline", "on") == "on",
                timezone_name=request.form.get("custom_timezone") or current_user.timezone,
                refund_type=request.form.get("custom_refund_type") or "original_payment",
                conditions=request.form.get("custom_conditions") or "",
            )
        else:
            selected_policy = resolve_applicable_policy(selected_shop, selected_product)

        purchase = Purchase(
            reference_code=generate_reference_code("RW"),
            user_id=current_user.id,
            shop_id=selected_shop.id,
            product_id=selected_product.id,
            purchase_date=purchase_date,
            quantity=quantity,
            price=price,
            currency=currency,
            order_number=order_number or None,
            notes=notes or None,
            item_condition=item_condition,
            has_original_packaging=has_original_packaging,
            tags_intact=tags_intact,
            is_damaged_or_defective=is_damaged,
            invoice_filename=invoice_saved,
            product_photo_filename=photo_saved,
        )

        if selected_policy is not None:
            purchase.apply_policy_snapshot(selected_policy)
        else:
            purchase.snapshot_policy_title = "Default 7-Day Window"
            purchase.snapshot_return_days = 7
            purchase.snapshot_day_type = "calendar"
            purchase.snapshot_inclusive_deadline = True
            purchase.snapshot_timezone = selected_shop.default_timezone or current_user.timezone
            purchase.snapshot_conditions = "Keep receipt and original packaging."
            purchase.snapshot_refund_type = "original_payment"
            purchase.snapshot_requires_receipt = True
            purchase.snapshot_requires_original_packaging = True
            purchase.snapshot_requires_unused = True
            purchase.snapshot_restocking_fee_pct = 0.0

        purchase.computed_deadline_date = calculate_deadline_date(
            purchase.purchase_date,
            purchase.snapshot_return_days,
            purchase.snapshot_day_type,
        )

        db.session.add(purchase)
        db.session.flush()

        record_history(
            purchase_id=purchase.id,
            actor_id=current_user.id,
            action="purchase_registered",
            details=(
                f"Registered {selected_product.product_name} from {selected_shop.shop_name}. "
                f"Locked {purchase.snapshot_return_days}-day ({purchase.snapshot_day_type}) policy "
                f"with deadline {purchase.computed_deadline_date.strftime('%b %d, %Y')}."
            ),
        )
        db.session.commit()
        sync_customer_deadline_notifications(current_user)

        flash(
            f"Purchase {purchase.reference_code} added. Return deadline locked at "
            f"{purchase.computed_deadline_date.strftime('%b %d, %Y')}.",
            "success",
        )
        return redirect(url_for("customer.purchase_details", purchase_id=purchase.id))

    return _render_add_purchase_form(shops, {})


@customer_bp.route("/purchase/<int:purchase_id>")
@role_required("customer")
def purchase_details(purchase_id: int):
    purchase = _owned_purchase_or_404(purchase_id)
    report = evaluate_eligibility(purchase, expiring_soon_days=current_user.alert_lead_days)
    return render_template(
        "customer/purchase_details.html",
        purchase=purchase,
        report=report,
    )


@customer_bp.route("/purchase/<int:purchase_id>/summary.pdf")
@role_required("customer")
def download_eligibility_pdf(purchase_id: int):
    purchase = _owned_purchase_or_404(purchase_id)
    report = evaluate_eligibility(purchase, expiring_soon_days=current_user.alert_lead_days)
    pdf_stream = build_eligibility_pdf(purchase, report)
    return send_file(
        pdf_stream,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"{purchase.reference_code}-eligibility-summary.pdf",
    )


@customer_bp.route("/purchase/<int:purchase_id>/edit", methods=["GET", "POST"])
@role_required("customer")
def edit_purchase(purchase_id: int):
    purchase = _owned_purchase_or_404(purchase_id)

    if request.method == "POST":
        purchase_date = parse_iso_date(request.form.get("purchase_date"))
        quantity = parse_positive_int(request.form.get("quantity"), default=purchase.quantity)
        price = parse_non_negative_float(request.form.get("price"), default=purchase.price)
        order_number = (request.form.get("order_number") or "").strip()
        notes = (request.form.get("notes") or "").strip()
        item_condition = (request.form.get("item_condition") or purchase.item_condition).strip()
        has_original_packaging = request.form.get("has_original_packaging") == "on"
        tags_intact = request.form.get("tags_intact") == "on"
        is_damaged = request.form.get("is_damaged_or_defective") == "on"

        errors = []
        if purchase_date is None:
            errors.append("Please enter a valid purchase date.")
        elif purchase_date > date.today():
            errors.append("Purchase date cannot be in the future.")
        if quantity is None or quantity < 1:
            errors.append("Quantity must be at least 1.")
        if price is None:
            errors.append("Price must be non-negative.")

        invoice_file = request.files.get("invoice_file")
        if invoice_file and invoice_file.filename:
            new_inv = save_uploaded_file(
                invoice_file,
                current_app.config["INVOICE_UPLOAD_FOLDER"],
                current_app.config["ALLOWED_INVOICE_EXTENSIONS"],
                prefix="inv",
            )
            if new_inv is None:
                errors.append("Invoice file must be PDF, PNG, JPG, or WEBP.")
        else:
            new_inv = None

        photo_file = request.files.get("product_photo")
        if photo_file and photo_file.filename:
            new_photo = save_uploaded_file(
                photo_file,
                current_app.config["PHOTO_UPLOAD_FOLDER"],
                current_app.config["ALLOWED_IMAGE_EXTENSIONS"],
                prefix="prod",
            )
            if new_photo is None:
                errors.append("Product photograph must be PNG, JPG, or WEBP.")
        else:
            new_photo = None

        if errors:
            remove_uploaded_file(current_app.config["INVOICE_UPLOAD_FOLDER"], new_inv)
            remove_uploaded_file(current_app.config["PHOTO_UPLOAD_FOLDER"], new_photo)
            for msg in errors:
                flash(msg, "danger")
            return render_template(
                "customer/edit_purchase.html",
                purchase=purchase,
                conditions=ITEM_CONDITIONS,
                today_iso=date.today().isoformat(),
            ), 400

        if purchase.active_return_request is None:
            purchase.purchase_date = purchase_date
            purchase.quantity = quantity
            purchase.price = price
            purchase.computed_deadline_date = compute_snapshot_deadline(purchase, purchase_date)

        purchase.order_number = order_number or None
        purchase.notes = notes or None
        purchase.item_condition = (
            item_condition if item_condition in dict(ITEM_CONDITIONS) else purchase.item_condition
        )
        purchase.has_original_packaging = has_original_packaging
        purchase.tags_intact = tags_intact
        purchase.is_damaged_or_defective = is_damaged

        if new_inv:
            remove_uploaded_file(
                current_app.config["INVOICE_UPLOAD_FOLDER"], purchase.invoice_filename
            )
            purchase.invoice_filename = new_inv
        if new_photo:
            remove_uploaded_file(
                current_app.config["PHOTO_UPLOAD_FOLDER"], purchase.product_photo_filename
            )
            purchase.product_photo_filename = new_photo

        record_history(
            purchase_id=purchase.id,
            actor_id=current_user.id,
            action="condition_updated",
            details=f"Updated purchase proof / condition ({purchase.condition_label}).",
        )
        db.session.commit()
        flash("Purchase record updated while preserving the locked policy snapshot.", "success")
        return redirect(url_for("customer.purchase_details", purchase_id=purchase.id))

    return render_template(
        "customer/edit_purchase.html",
        purchase=purchase,
        conditions=ITEM_CONDITIONS,
        today_iso=date.today().isoformat(),
    )


@customer_bp.route("/purchase/<int:purchase_id>/delete", methods=["POST"])
@role_required("customer")
def delete_purchase(purchase_id: int):
    purchase = _owned_purchase_or_404(purchase_id)
    if purchase.active_return_request is not None:
        flash("Cannot delete a purchase with an active return request.", "warning")
        return redirect(url_for("customer.purchase_details", purchase_id=purchase.id))

    remove_uploaded_file(current_app.config["INVOICE_UPLOAD_FOLDER"], purchase.invoice_filename)
    remove_uploaded_file(current_app.config["PHOTO_UPLOAD_FOLDER"], purchase.product_photo_filename)
    Notification.query.filter_by(purchase_id=purchase.id).delete()
    db.session.delete(purchase)
    db.session.commit()
    flash("Purchase removed from your tracker.", "info")
    return redirect(url_for("customer.my_purchases"))


@customer_bp.route("/return-eligibility")
@role_required("customer")
def return_eligibility():
    purchases = (
        Purchase.query.filter_by(user_id=current_user.id)
        .order_by(Purchase.computed_deadline_date.asc())
        .all()
    )
    reports = []
    totals = {"eligible_count": 0, "action_needed_count": 0, "total_refundable": 0.0}
    for p in purchases:
        rep = evaluate_eligibility(p, expiring_soon_days=current_user.alert_lead_days)
        reports.append({"purchase": p, "report": rep})
        if rep.is_eligible:
            totals["eligible_count"] += 1
            totals["total_refundable"] += rep.estimated_refund_amount
        elif rep.overall_status == "action_needed":
            totals["action_needed_count"] += 1

    return render_template(
        "customer/return_eligibility.html",
        reports=reports,
        totals=totals,
    )


@customer_bp.route("/return-history")
@role_required("customer")
def return_history():
    entries = (
        ReturnHistory.query.join(Purchase)
        .filter(Purchase.user_id == current_user.id)
        .order_by(ReturnHistory.action_date.desc())
        .all()
    )
    return render_template("customer/return_history.html", entries=entries)


@customer_bp.route("/notifications")
@role_required("customer")
def notifications():
    sync_customer_deadline_notifications(current_user)
    filter_mode = (request.args.get("filter") or "all").strip().lower()
    query = Notification.query.filter_by(user_id=current_user.id)
    if filter_mode == "unread":
        query = query.filter_by(is_read=False)
    items = query.order_by(Notification.created_at.desc()).all()
    return render_template(
        "customer/notifications.html",
        notifications=items,
        filter_mode=filter_mode,
    )


@customer_bp.route("/notifications/<int:notif_id>/read", methods=["POST"])
@role_required("customer")
def mark_notification_read(notif_id: int):
    notif = db.session.get(Notification, notif_id)
    if notif and notif.user_id == current_user.id:
        notif.is_read = True
        db.session.commit()
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"ok": True})
    return redirect(url_for("customer.notifications"))


@customer_bp.route("/notifications/read-all", methods=["POST"])
@role_required("customer")
def mark_all_notifications_read():
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    flash("All notifications marked as read.", "success")
    return redirect(url_for("customer.notifications"))


@customer_bp.route("/profile", methods=["GET", "POST"])
@role_required("customer")
def profile():
    if request.method == "POST":
        action = request.form.get("action", "profile")
        if action == "password":
            current_pw = request.form.get("current_password") or ""
            new_pw = request.form.get("new_password") or ""
            confirm_pw = request.form.get("confirm_password") or ""
            if not current_user.check_password(current_pw):
                flash("Current password is incorrect.", "danger")
                return redirect(url_for("customer.profile"))
            ok_pw, msg = validate_password_strength(new_pw)
            if not ok_pw:
                flash(msg, "danger")
                return redirect(url_for("customer.profile"))
            if new_pw != confirm_pw:
                flash("New password confirmation does not match.", "danger")
                return redirect(url_for("customer.profile"))
            current_user.set_password(new_pw)
            db.session.commit()
            flash("Password updated successfully.", "success")
            return redirect(url_for("customer.profile"))

        name = (request.form.get("name") or "").strip()
        phone = (request.form.get("phone") or "").strip()
        tz_name = (request.form.get("timezone") or current_user.timezone).strip()
        lead_days = parse_positive_int(request.form.get("alert_lead_days"), default=3)

        if len(name) < 2:
            flash("Name must be at least 2 characters.", "danger")
            return redirect(url_for("customer.profile"))

        current_user.name = name
        current_user.phone = phone or None
        if is_valid_timezone(tz_name):
            current_user.timezone = tz_name
        current_user.alert_lead_days = max(1, min(14, lead_days or 3))
        db.session.commit()
        flash("Profile preferences saved.", "success")
        return redirect(url_for("customer.profile"))

    return render_template("customer/profile.html", timezones=TIMEZONE_CHOICES)



@customer_bp.route("/api/summary")
@role_required("customer")
def customer_summary_api():
    """Return purchase window health summary JSON for the current customer."""
    purchases = Purchase.query.filter_by(user_id=current_user.id).all()
    summary = summarize_purchase_windows(purchases, expiring_soon_days=current_user.alert_lead_days)
    return jsonify(summary)



@customer_bp.route("/api/purchases")
@role_required("customer")
def customer_purchases_api():
    """Return JSON list of tracked purchases and locked deadlines for the signed-in customer."""
    purchases = Purchase.query.filter_by(user_id=current_user.id).order_by(Purchase.computed_deadline_date.asc()).all()
    return jsonify(
        {
            "count": len(purchases),
            "purchases": [
                {
                    "id": p.id,
                    "reference_code": p.reference_code,
                    "product_name": p.product.product_name if p.product else "",
                    "shop_name": p.shop.shop_name if p.shop else "",
                    "deadline_date": p.computed_deadline_date.isoformat(),
                    "return_days": p.snapshot_return_days,
                }
                for p in purchases
            ],
        }
    )



@customer_bp.route("/api/notifications-count")
@role_required("customer")
def customer_notifications_count_api():
    """Return unread, read, and total notifications JSON for the signed-in customer."""
    payload = get_notification_summary(current_user.id)
    payload["user_id"] = current_user.id
    return jsonify(payload)



@customer_bp.route("/api/digest")
@role_required("customer")
def customer_digest_api():
    """Return soonest-expiring open return deadlines for the signed-in buyer."""
    items = build_customer_digest_items(current_user)
    return jsonify({"count": len(items), "items": items})



@customer_bp.route("/api/protection-score")
@role_required("customer")
def customer_protection_score_api():
    """Return buyer receipt & proof completeness score JSON."""
    purchases = Purchase.query.filter_by(user_id=current_user.id).all()
    payload = compute_buyer_protection_score(purchases)
    payload["user_id"] = current_user.id
    return jsonify(payload)
