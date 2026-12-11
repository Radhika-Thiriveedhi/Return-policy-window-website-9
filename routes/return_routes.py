"""Return request submission, live ticket tracking, and cancellation routes."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from flask import Blueprint, abort, current_app, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from models.purchase import Purchase
from models.return_request import RETURN_REASONS, ReturnRequest
from services.eligibility_service import evaluate_eligibility
from services.invoice_service import remove_uploaded_file, save_uploaded_file
from services.notification_service import create_notification, record_history
from utils.decorators import role_required
from utils.helpers import generate_reference_code

return_bp = Blueprint("returns", __name__, url_prefix="/returns")


@return_bp.route("/request/<int:purchase_id>", methods=["GET", "POST"])
@role_required("customer")
def request_return(purchase_id: int):
    purchase = db.session.get(Purchase, purchase_id)
    if purchase is None:
        abort(404)
    if purchase.user_id != current_user.id:
        abort(403)

    report = evaluate_eligibility(purchase, expiring_soon_days=current_user.alert_lead_days)

    if request.method == "POST":
        if not report.is_eligible:
            flash(
                "This purchase does not currently pass all eligibility checks. Review the audit below.",
                "danger",
            )
            return redirect(url_for("returns.request_return", purchase_id=purchase.id))

        reason = (request.form.get("reason") or "").strip()
        description = (request.form.get("description") or "").strip()
        resolution = (
            request.form.get("requested_resolution") or purchase.snapshot_refund_type
        ).strip()

        errors = []
        if reason not in dict(RETURN_REASONS):
            errors.append("Please select a valid return reason.")
        if len(description) < 10:
            errors.append("Please provide a short description (at least 10 characters) for the seller.")
        if resolution not in ("original_payment", "store_credit", "exchange_only", "exchange"):
            resolution = "original_payment"

        evidence_file = request.files.get("evidence_file")
        evidence_saved = None
        if evidence_file and evidence_file.filename:
            evidence_saved = save_uploaded_file(
                evidence_file,
                current_app.config["EVIDENCE_UPLOAD_FOLDER"],
                current_app.config["ALLOWED_IMAGE_EXTENSIONS"],
                prefix="ev",
            )
            if evidence_saved is None:
                errors.append("Return evidence photograph must be PNG, JPG, or WEBP.")

        if errors:
            remove_uploaded_file(current_app.config["EVIDENCE_UPLOAD_FOLDER"], evidence_saved)
            for msg in errors:
                flash(msg, "danger")
            return (
                render_template(
                    "returns/request_return.html",
                    purchase=purchase,
                    report=report,
                    reasons=RETURN_REASONS,
                    form_data=request.form,
                ),
                400,
            )

        ticket = ReturnRequest(
            ticket_code=generate_reference_code("RET"),
            purchase_id=purchase.id,
            user_id=current_user.id,
            shop_id=purchase.shop_id,
            reason=reason,
            description=description,
            requested_resolution=resolution,
            evidence=evidence_saved,
            status="pending",
            eligibility_snapshot_json=json.dumps(report.to_dict()),
            refund_amount=report.estimated_refund_amount,
        )
        db.session.add(ticket)
        db.session.flush()

        record_history(
            purchase_id=purchase.id,
            return_request_id=ticket.id,
            actor_id=current_user.id,
            action="return_submitted",
            details=(
                f"Submitted return request {ticket.ticket_code} ({ticket.reason_label}) "
                f"before {report.deadline.deadline_date.strftime('%b %d, %Y')} cutoff."
            ),
        )

        create_notification(
            user_id=current_user.id,
            purchase_id=purchase.id,
            return_request_id=ticket.id,
            category="return_update",
            title=f"Return request submitted: {ticket.ticket_code}",
            message=(
                f"Your return request for {purchase.product.product_name} was logged with "
                f"{purchase.shop.shop_name}."
            ),
            link_url=url_for("returns.request_details", request_id=ticket.id),
        )

        if purchase.shop and purchase.shop.owner_id:
            create_notification(
                user_id=purchase.shop.owner_id,
                purchase_id=purchase.id,
                return_request_id=ticket.id,
                category="shop_alert",
                title=f"New return request {ticket.ticket_code}",
                message=(
                    f"{current_user.name} submitted a return request for "
                    f"{purchase.product.product_name} ({ticket.reason_label})."
                ),
                link_url=url_for("shop.return_requests"),
            )

        db.session.commit()
        flash(f"Return request {ticket.ticket_code} submitted successfully.", "success")
        return redirect(url_for("returns.request_details", request_id=ticket.id))

    return render_template(
        "returns/request_return.html",
        purchase=purchase,
        report=report,
        reasons=RETURN_REASONS,
        form_data={},
    )


@return_bp.route("/details/<int:request_id>")
@login_required
def request_details(request_id: int):
    ticket = db.session.get(ReturnRequest, request_id)
    if ticket is None:
        abort(404)

    is_customer_owner = ticket.user_id == current_user.id
    is_shop_owner = bool(ticket.shop and ticket.shop.owner_id == current_user.id)
    if not (is_customer_owner or is_shop_owner or current_user.is_admin):
        abort(403)

    eligibility_snapshot = None
    if ticket.eligibility_snapshot_json:
        try:
            eligibility_snapshot = json.loads(ticket.eligibility_snapshot_json)
        except ValueError:
            eligibility_snapshot = None

    return render_template(
        "returns/request_details.html",
        ticket=ticket,
        eligibility_snapshot=eligibility_snapshot,
    )


@return_bp.route("/cancel/<int:request_id>", methods=["POST"])
@role_required("customer")
def cancel_request(request_id: int):
    ticket = db.session.get(ReturnRequest, request_id)
    if ticket is None:
        abort(404)
    if ticket.user_id != current_user.id:
        abort(403)

    if ticket.status not in ("pending", "under_review"):
        flash("Only pending or under-review return tickets can be cancelled.", "warning")
        return redirect(url_for("returns.request_details", request_id=ticket.id))

    ticket.status = "cancelled"
    ticket.updated_at = datetime.now(timezone.utc)
    record_history(
        purchase_id=ticket.purchase_id,
        return_request_id=ticket.id,
        actor_id=current_user.id,
        action="return_cancelled",
        details=f"Customer cancelled return ticket {ticket.ticket_code}.",
    )
    db.session.commit()
    flash(f"Ticket {ticket.ticket_code} has been cancelled.", "info")
    return redirect(url_for("returns.return_status"))


@return_bp.route("/status")
@role_required("customer")
def return_status():
    status_filter = (request.args.get("status") or "all").strip().lower()
    query = ReturnRequest.query.filter_by(user_id=current_user.id)
    if status_filter != "all":
        query = query.filter_by(status=status_filter)
    tickets = query.order_by(ReturnRequest.created_at.desc()).all()
    return render_template(
        "returns/return_status.html",
        tickets=tickets,
        status_filter=status_filter,
    )



@return_bp.route("/api/my-tickets")
@role_required("customer")
def my_tickets_api():
    """Return customer's return requests serialized as JSON."""
    tickets = ReturnRequest.query.filter_by(user_id=current_user.id).order_by(ReturnRequest.created_at.desc()).all()
    return jsonify(
        {
            "count": len(tickets),
            "tickets": [
                {
                    "id": t.id,
                    "ticket_code": t.ticket_code,
                    "status": t.status,
                    "reason": t.reason,
                    "requested_resolution": t.requested_resolution,
                    "refund_amount": t.refund_amount,
                }
                for t in tickets
            ],
        }
    )



@return_bp.route("/api/eligibility-check/<int:purchase_id>")
@role_required("customer")
def eligibility_check_api(purchase_id: int):
    """Expose full 5-point eligibility audit breakdown as JSON for purchase owner."""
    purchase = db.session.get(Purchase, purchase_id)
    if purchase is None:
        abort(404)
    if purchase.user_id != current_user.id:
        abort(403)
    report = evaluate_eligibility(purchase, expiring_soon_days=current_user.alert_lead_days)
    return jsonify(report.to_dict())



@return_bp.route("/api/ticket/<int:request_id>")
@login_required
def ticket_details_api(request_id: int):
    """Return role-authorized JSON details for a single return request ticket."""
    ticket = db.session.get(ReturnRequest, request_id)
    if ticket is None:
        abort(404)
    allowed = (
        current_user.is_admin
        or ticket.user_id == current_user.id
        or (ticket.shop and ticket.shop.owner_id == current_user.id)
    )
    if not allowed:
        abort(403)
    return jsonify(
        {
            "id": ticket.id,
            "ticket_code": ticket.ticket_code,
            "status": ticket.status,
            "reason": ticket.reason,
            "requested_resolution": ticket.requested_resolution,
            "refund_amount": ticket.refund_amount,
            "purchase_id": ticket.purchase_id,
        }
    )
