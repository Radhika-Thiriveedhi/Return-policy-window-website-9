"""Administrator routes: platform oversight, user/shop moderation, policy audit, and CSV reports."""

from __future__ import annotations

import csv
from collections import Counter
from io import StringIO

from flask import Blueprint, Response, abort, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user

from extensions import db
from models.purchase import Purchase
from models.return_policy import ReturnPolicy
from models.return_request import ReturnRequest
from models.shop import Shop
from models.user import User
from services.eligibility_service import evaluate_eligibility, get_shop_request_breakdown
from services.policy_service import get_policy_adoption_summary
from utils.decorators import role_required
from utils.validators import sanitize_csv_cell

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


@admin_bp.route("/dashboard")
@role_required("admin")
def dashboard():
    stats = {
        "users": User.query.count(),
        "customers": User.query.filter_by(role="customer").count(),
        "shop_owners": User.query.filter_by(role="shop_owner").count(),
        "shops": Shop.query.count(),
        "verified_shops": Shop.query.filter_by(is_verified=True).count(),
        "policies": ReturnPolicy.query.filter_by(is_active=True).count(),
        "purchases": Purchase.query.count(),
        "return_requests": ReturnRequest.query.count(),
        "open_requests": ReturnRequest.query.filter(
            ReturnRequest.status.in_(["pending", "under_review"])
        ).count(),
    }

    recent_purchases = (
        Purchase.query.order_by(Purchase.created_at.desc()).limit(6).all()
    )
    purchase_rows = [
        {"purchase": p, "report": evaluate_eligibility(p)} for p in recent_purchases
    ]
    recent_requests = (
        ReturnRequest.query.order_by(ReturnRequest.created_at.desc()).limit(6).all()
    )

    return render_template(
        "admin/dashboard.html",
        stats=stats,
        purchase_rows=purchase_rows,
        recent_requests=recent_requests,
    )


@admin_bp.route("/users")
@role_required("admin")
def users():
    role_filter = (request.args.get("role") or "all").strip().lower()
    search_q = (request.args.get("q") or "").strip().lower()

    query = User.query
    if role_filter in ("customer", "shop_owner", "admin"):
        query = query.filter_by(role=role_filter)
    users_list = query.order_by(User.created_at.desc()).all()

    if search_q:
        users_list = [
            u
            for u in users_list
            if search_q in u.name.lower() or search_q in u.email.lower()
        ]

    return render_template(
        "admin/users.html",
        users=users_list,
        role_filter=role_filter,
        search_q=request.args.get("q", ""),
    )


@admin_bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@role_required("admin")
def toggle_user_active(user_id: int):
    user = db.session.get(User, user_id)
    if user is None:
        abort(404)
    if user.id == current_user.id:
        flash("You cannot deactivate your own admin account.", "warning")
        return redirect(url_for("admin.users"))
    user.is_active = not user.is_active
    db.session.commit()
    flash(
        f"User {user.email} is now {'active' if user.is_active else 'suspended'}.",
        "info",
    )
    return redirect(url_for("admin.users"))


@admin_bp.route("/shops")
@role_required("admin")
def shops():
    shops_list = Shop.query.order_by(Shop.is_verified.desc(), Shop.created_at.desc()).all()
    return render_template("admin/shops.html", shops=shops_list)


@admin_bp.route("/shops/<int:shop_id>/verify", methods=["POST"])
@role_required("admin")
def toggle_shop_verified(shop_id: int):
    shop = db.session.get(Shop, shop_id)
    if shop is None:
        abort(404)
    shop.is_verified = not shop.is_verified
    db.session.commit()
    flash(
        f"{shop.shop_name} marked {'verified' if shop.is_verified else 'unverified'}.",
        "success",
    )
    return redirect(url_for("admin.shops"))


@admin_bp.route("/shops/<int:shop_id>/toggle", methods=["POST"])
@role_required("admin")
def toggle_shop_active(shop_id: int):
    shop = db.session.get(Shop, shop_id)
    if shop is None:
        abort(404)
    shop.is_active = not shop.is_active
    db.session.commit()
    flash(
        f"{shop.shop_name} is now {'active' if shop.is_active else 'inactive'}.",
        "info",
    )
    return redirect(url_for("admin.shops"))


@admin_bp.route("/policies")
@role_required("admin")
def policies():
    policies_list = ReturnPolicy.query.order_by(ReturnPolicy.updated_at.desc()).all()
    return render_template("admin/policies.html", policies=policies_list)


@admin_bp.route("/policies/<int:policy_id>/toggle", methods=["POST"])
@role_required("admin")
def toggle_policy_active(policy_id: int):
    policy = db.session.get(ReturnPolicy, policy_id)
    if policy is None:
        abort(404)
    policy.is_active = not policy.is_active
    db.session.commit()
    flash(
        f"Policy '{policy.title}' marked {'active' if policy.is_active else 'inactive'}.",
        "info",
    )
    return redirect(url_for("admin.policies"))


@admin_bp.route("/purchases")
@role_required("admin")
def purchases():
    purchases_list = Purchase.query.order_by(Purchase.created_at.desc()).all()
    rows = [{"purchase": p, "report": evaluate_eligibility(p)} for p in purchases_list]
    return render_template("admin/purchases.html", rows=rows)


@admin_bp.route("/reports")
@role_required("admin")
def reports():
    all_purchases = Purchase.query.all()
    all_requests = ReturnRequest.query.all()

    status_counts = Counter()
    total_tracked_value = 0.0
    eligible_value = 0.0
    for p in all_purchases:
        rep = evaluate_eligibility(p)
        status_counts[rep.overall_status] += 1
        total_tracked_value += p.total_amount
        if rep.is_eligible:
            eligible_value += rep.estimated_refund_amount

    reason_counts = Counter(r.reason_label for r in all_requests)
    ticket_status_counts = Counter(r.status for r in all_requests)

    shop_rows = []
    for shop in Shop.query.order_by(Shop.shop_name.asc()).all():
        shop_reqs = [r for r in all_requests if r.shop_id == shop.id]
        approved = sum(1 for r in shop_reqs if r.status in ("approved", "refunded"))
        shop_rows.append(
            {
                "shop": shop,
                "purchases": len(shop.purchases),
                "policies": len(shop.active_policies),
                "requests": len(shop_reqs),
                "approval_rate": round((approved / len(shop_reqs)) * 100) if shop_reqs else 0,
            }
        )

    return render_template(
        "admin/reports.html",
        status_counts=dict(status_counts),
        reason_counts=dict(reason_counts),
        ticket_status_counts=dict(ticket_status_counts),
        total_tracked_value=total_tracked_value,
        eligible_value=eligible_value,
        total_purchases=len(all_purchases),
        total_requests=len(all_requests),
        shop_rows=shop_rows,
    )


@admin_bp.route("/reports/export.csv")
@role_required("admin")
def export_csv():
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "Reference",
            "Customer",
            "Seller",
            "Product",
            "Purchase Date",
            "Locked Window",
            "Day Type",
            "Deadline Date",
            "Timezone",
            "Eligibility Status",
            "Total Amount",
            "Estimated Refund",
            "Active Return Ticket",
        ]
    )

    for p in Purchase.query.order_by(Purchase.created_at.desc()).all():
        rep = evaluate_eligibility(p)
        writer.writerow(
            [
                sanitize_csv_cell(p.reference_code),
                sanitize_csv_cell(p.customer.email if p.customer else ""),
                sanitize_csv_cell(p.shop.shop_name if p.shop else ""),
                sanitize_csv_cell(p.product.product_name if p.product else ""),
                p.purchase_date.isoformat(),
                p.snapshot_return_days,
                sanitize_csv_cell(p.snapshot_day_type),
                rep.deadline.deadline_date.isoformat(),
                sanitize_csv_cell(p.snapshot_timezone),
                sanitize_csv_cell(rep.overall_label),
                sanitize_csv_cell(f"{p.total_amount:.2f} {p.currency}"),
                sanitize_csv_cell(f"{rep.estimated_refund_amount:.2f} {p.currency}"),
                sanitize_csv_cell(rep.active_request_ticket or "None"),
            ]
        )

    csv_bytes = output.getvalue()
    return Response(
        csv_bytes,
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=returnwindow-platform-report.csv"},
    )



@admin_bp.route("/api/overview")
@role_required("admin")
def admin_overview_api():
    """Expose admin governance counts and policy adoption metrics as JSON."""
    return jsonify(
        {
            "users": User.query.count(),
            "shops": Shop.query.count(),
            "purchases": Purchase.query.count(),
            "return_requests": ReturnRequest.query.count(),
            "policies": get_policy_adoption_summary(),
        }
    )



@admin_bp.route("/api/shops")
@role_required("admin")
def admin_shops_api():
    """Return directory of registered storefronts and verification flags for moderation."""
    shops_list = Shop.query.order_by(Shop.shop_name.asc()).all()
    return jsonify(
        {
            "count": len(shops_list),
            "shops": [
                {
                    "id": s.id,
                    "shop_name": s.shop_name,
                    "category": s.category,
                    "is_verified": s.is_verified,
                    "is_active": s.is_active,
                }
                for s in shops_list
            ],
        }
    )



@admin_bp.route("/api/requests-breakdown")
@role_required("admin")
def admin_requests_breakdown_api():
    """Expose platform-wide return request counts by status for admins."""
    all_reqs = ReturnRequest.query.all()
    return jsonify({"total": len(all_reqs), "by_status": get_shop_request_breakdown(all_reqs)})
