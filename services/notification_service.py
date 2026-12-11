"""Notification generation, deadline alert syncing, and return history audit logging."""

from __future__ import annotations

from datetime import date, datetime

from extensions import db
from models.notification import Notification
from models.return_request import ReturnHistory
from services.deadline_service import evaluate_purchase_deadline


def create_notification(
    user_id: int,
    title: str,
    message: str,
    category: str = "system",
    purchase_id: int | None = None,
    return_request_id: int | None = None,
    link_url: str | None = None,
) -> Notification:
    """Persist an in-app notification for a user."""
    notif = Notification(
        user_id=user_id,
        title=title.strip(),
        message=message.strip(),
        category=category,
        purchase_id=purchase_id,
        return_request_id=return_request_id,
        link_url=link_url,
        is_read=False,
    )
    db.session.add(notif)
    return notif


def record_history(
    purchase_id: int,
    action: str,
    details: str,
    actor_id: int | None = None,
    return_request_id: int | None = None,
) -> ReturnHistory:
    """Append an immutable entry to the return_history table."""
    entry = ReturnHistory(
        purchase_id=purchase_id,
        return_request_id=return_request_id,
        actor_id=actor_id,
        action=action,
        details=details,
    )
    db.session.add(entry)
    return entry


def _emit_deadline_alert_if_new(
    user_id: int,
    purchase_id: int,
    category: str,
    title: str,
    message: str,
) -> int:
    exists = Notification.query.filter_by(
        user_id=user_id,
        purchase_id=purchase_id,
        category=category,
    ).first()
    if exists:
        return 0
    create_notification(
        user_id=user_id,
        purchase_id=purchase_id,
        category=category,
        title=title,
        message=message,
        link_url=f"/customer/purchase/{purchase_id}",
    )
    return 1


def sync_customer_deadline_notifications(
    user,
    as_of: date | datetime | None = None,
) -> int:
    """Idempotently create expiring-soon and newly-expired alerts for a customer's purchases."""
    lead_days = max(1, int(getattr(user, "alert_lead_days", 3) or 3))
    created = 0

    for purchase in user.purchases:
        if purchase.active_return_request is not None:
            continue

        deadline = evaluate_purchase_deadline(
            purchase,
            as_of=as_of,
            expiring_soon_days=lead_days,
        )

        if not deadline.is_returnable:
            continue

        product_name = purchase.product.product_name if purchase.product else "Item"
        shop_name = purchase.shop.shop_name if purchase.shop else "Seller"

        if deadline.window_status == "expiring_soon":
            created += _emit_deadline_alert_if_new(
                user.id,
                purchase.id,
                "deadline_warning",
                f"Return window closing soon: {product_name}",
                f"Your return window for {product_name} ({shop_name}) closes on {deadline.deadline_date.strftime('%b %d, %Y')} — {deadline.countdown_label}.",
            )
        elif deadline.window_status == "expired":
            created += _emit_deadline_alert_if_new(
                user.id,
                purchase.id,
                "deadline_expired",
                f"Return window expired: {product_name}",
                f"The {purchase.snapshot_return_days}-day return period for {product_name} ({shop_name}) ended on {deadline.deadline_date.strftime('%b %d, %Y')}.",
            )

    if created:
        db.session.commit()
    return created


def unread_notification_count(user_id: int) -> int:
    return Notification.query.filter_by(user_id=user_id, is_read=False).count()



def get_notification_summary(user_id: int) -> dict[str, int]:
    """Return total, unread, and read notification counts for a user ID."""
    total = Notification.query.filter_by(user_id=user_id).count()
    unread = unread_notification_count(user_id)
    return {"total": total, "unread": unread, "read": max(0, total - unread)}



def build_customer_digest_items(user, limit: int = 5) -> list[dict]:
    """Return top upcoming return deadline digest entries ordered soonest-first."""
    lead_days = max(1, int(getattr(user, "alert_lead_days", 3) or 3))
    digest = []
    for p in getattr(user, "purchases", []):
        if p.active_return_request is not None:
            continue
        dl = evaluate_purchase_deadline(p, expiring_soon_days=lead_days)
        if dl.is_returnable and dl.is_within_window:
            digest.append(
                {
                    "purchase_id": p.id,
                    "reference_code": p.reference_code,
                    "product_name": p.product.product_name if p.product else "",
                    "days_remaining": dl.days_remaining,
                    "deadline_date": dl.deadline_date.isoformat(),
                    "status": dl.window_status,
                }
            )
    digest.sort(key=lambda item: item["days_remaining"])
    return digest[: max(1, min(limit, 25))]
