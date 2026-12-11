"""Public landing, interactive deadline simulator, protected uploads, and blueprint registration."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from flask import Blueprint, abort, current_app, jsonify, render_template, request, send_from_directory
from flask_login import current_user, login_required

from models.purchase import Purchase
from models.return_request import ReturnRequest
from models.return_policy import ReturnPolicy
from models.shop import Shop
from routes.admin_routes import admin_bp
from routes.auth_routes import auth_bp
from routes.customer_routes import customer_bp
from routes.return_routes import return_bp
from routes.shop_routes import shop_bp
from services.deadline_service import evaluate_deadline
from services.policy_service import get_policy_adoption_summary
from utils.helpers import TIMEZONE_CHOICES
from utils.validators import parse_iso_date, parse_positive_int

public_bp = Blueprint("public", __name__)


@public_bp.route("/")
def index():
    verified_shops = (
        Shop.query.filter_by(is_active=True, is_verified=True)
        .order_by(Shop.shop_name.asc())
        .limit(6)
        .all()
    )
    return render_template(
        "index.html",
        verified_shops=verified_shops,
        timezones=TIMEZONE_CHOICES,
        today_iso=date.today().isoformat(),
    )


@public_bp.route("/api/simulate-deadline", methods=["POST"])
def simulate_deadline_api():
    payload = request.get_json(silent=True) or request.form
    purchase_date = parse_iso_date(payload.get("purchase_date")) or date.today()
    return_days = parse_positive_int(payload.get("return_days"), default=7)
    day_type = (payload.get("day_type") or "calendar").strip().lower()
    inclusive = str(payload.get("inclusive_deadline", "true")).lower() in ("true", "1", "on", "yes")
    tz_name = (payload.get("timezone") or "Asia/Kolkata").strip()
    refund_type = (payload.get("refund_type") or "original_payment").strip()

    result = evaluate_deadline(
        purchase_date=purchase_date,
        return_days=return_days if return_days is not None else 7,
        day_type=day_type,
        inclusive_deadline=inclusive,
        timezone_name=tz_name,
        refund_type=refund_type,
    )
    return jsonify(result.to_dict())


def _is_upload_authorized(bucket: str, filename: str) -> bool:
    """Check admin role, buyer ownership, or merchant shop ownership for a stored upload."""
    if current_user.is_admin:
        return True
    model_map = {
        "invoices": (Purchase, "invoice_filename"),
        "product_photos": (Purchase, "product_photo_filename"),
        "return_evidence": (ReturnRequest, "evidence"),
    }
    entry = model_map.get(bucket)
    if not entry:
        return False
    model_cls, field_name = entry
    match = model_cls.query.filter_by(**{field_name: filename}).first()
    if not match:
        return False
    return match.user_id == current_user.id or bool(match.shop and match.shop.owner_id == current_user.id)


@public_bp.route("/uploads/<bucket>/<path:filename>")
@login_required
def serve_upload(bucket: str, filename: str):
    bucket_map = {
        "invoices": current_app.config["INVOICE_UPLOAD_FOLDER"],
        "product_photos": current_app.config["PHOTO_UPLOAD_FOLDER"],
        "return_evidence": current_app.config["EVIDENCE_UPLOAD_FOLDER"],
    }
    target_dir = bucket_map.get(bucket)
    if target_dir is None:
        abort(404)
    if not filename or "/" in filename or "\\" in filename or ".." in filename or Path(filename).name != filename:
        abort(404)

    if not _is_upload_authorized(bucket, filename):
        abort(403)

    return send_from_directory(target_dir, filename)


def register_blueprints(app) -> None:
    """Attach all application blueprints."""
    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(customer_bp)
    app.register_blueprint(shop_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(return_bp)



@public_bp.route("/health")
def health_check():
    """Lightweight liveness check endpoint for monitoring and CI probes."""
    return jsonify({"status": "ok", "service": "returnwindow"})


@public_bp.route("/api/overview")
def platform_overview_api():
    """Return aggregate public directory statistics across verified sellers and policies."""
    return jsonify(
        {
            "verified_shops": Shop.query.filter_by(is_active=True, is_verified=True).count(),
            "active_policies": ReturnPolicy.query.filter_by(is_active=True).count(),
            "tracked_purchases": Purchase.query.count(),
            "open_return_requests": ReturnRequest.query.filter(ReturnRequest.status.in_(["pending", "under_review"])).count(),
        }
    )



@public_bp.route("/api/policies/public-stats")
def public_policy_stats_api():
    """Return aggregated public policy distribution statistics without sensitive user data."""
    data = get_policy_adoption_summary()
    data["status"] = "ok"
    return jsonify(data)
