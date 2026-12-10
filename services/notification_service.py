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
            exists = Notification.query.filter_by(
                user_id=user.id,
                purchase_id=purchase.id,
                category="deadline_warning",
            ).first()
            if not exists:
                create_notification(
                    user_id=user.id,
                    purchase_id=purchase.id,
                    category="deadline_warning",
                    title=f"Return window closing soon: {product_name}",
                    message=(
                        f"Your return window for {product_name} ({shop_name}) closes on "
                        f"{deadline.deadline_date.strftime('%b %d, %Y')} — {deadline.countdown_label}."
                    ),
                    link_url=f"/customer/purchase/{purchase.id}",
                )
                created += 1

        elif deadline.window_status == "expired":
            exists = Notification.query.filter_by(
                user_id=user.id,
                purchase_id=purchase.id,
                category="deadline_expired",
            ).first()
            if not exists:
                create_notification(
                    user_id=user.id,
                    purchase_id=purchase.id,
                    category="deadline_expired",
                    title=f"Return window expired: {product_name}",
                    message=(
                        f"The {purchase.snapshot_return_days}-day return period for {product_name} "
                        f"({shop_name}) ended on {deadline.deadline_date.strftime('%b %d, %Y')}."
                    ),
                    link_url=f"/customer/purchase/{purchase.id}",
                )
                created += 1

    if created:
        db.session.commit()
    return created


def unread_notification_count(user_id: int) -> int:
    return Notification.query.filter_by(user_id=user_id, is_read=False).count()
