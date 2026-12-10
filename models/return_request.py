"""Return request and immutable return history models."""

from __future__ import annotations

from datetime import datetime, timezone

from extensions import db

RETURN_REASONS = (
    ("defective", "Defective or malfunctioning"),
    ("damaged_in_transit", "Arrived damaged"),
    ("wrong_item", "Wrong item or variant delivered"),
    ("size_fit", "Size or fit does not match"),
    ("not_as_described", "Different from listing description"),
    ("changed_mind", "No longer needed / changed mind"),
    ("other", "Other reason"),
)

RETURN_STATUSES = (
    "pending",
    "under_review",
    "approved",
    "rejected",
    "refunded",
    "cancelled",
)


class ReturnRequest(db.Model):
    """Customer-submitted return claim reviewed by a shop owner or admin."""

    __tablename__ = "return_requests"

    id = db.Column(db.Integer, primary_key=True)
    ticket_code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    purchase_id = db.Column(db.Integer, db.ForeignKey("purchases.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shops.id"), nullable=False, index=True)

    reason = db.Column(db.String(64), nullable=False)
    description = db.Column(db.Text, nullable=False)
    requested_resolution = db.Column(db.String(32), nullable=False, default="original_payment")
    evidence = db.Column(db.String(255), nullable=True)  # stored filename in return_evidence
    status = db.Column(db.String(32), nullable=False, default="pending", index=True)
    eligibility_snapshot_json = db.Column(db.Text, nullable=True)

    shop_notes = db.Column(db.Text, nullable=True)
    reviewed_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    reviewed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    refund_amount = db.Column(db.Float, nullable=True)

    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    purchase = db.relationship("Purchase", back_populates="return_requests")
    customer = db.relationship("User", back_populates="return_requests", foreign_keys=[user_id])
    reviewer = db.relationship("User", foreign_keys=[reviewed_by])
    shop = db.relationship("Shop", back_populates="return_requests")
    history_entries = db.relationship(
        "ReturnHistory",
        back_populates="return_request",
        order_by="ReturnHistory.action_date.desc()",
    )

    @property
    def reason_label(self) -> str:
        return dict(RETURN_REASONS).get(self.reason, self.reason.replace("_", " ").title())

    def __repr__(self) -> str:
        return f"<ReturnRequest {self.ticket_code} status={self.status}>"


class ReturnHistory(db.Model):
    """Chronological audit log for purchase lifecycle and return actions."""

    __tablename__ = "return_history"

    id = db.Column(db.Integer, primary_key=True)
    purchase_id = db.Column(db.Integer, db.ForeignKey("purchases.id"), nullable=False, index=True)
    return_request_id = db.Column(
        db.Integer, db.ForeignKey("return_requests.id"), nullable=True, index=True
    )
    actor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    action = db.Column(db.String(64), nullable=False)
    details = db.Column(db.Text, nullable=True)
    action_date = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    purchase = db.relationship("Purchase", back_populates="history_entries")
    return_request = db.relationship("ReturnRequest", back_populates="history_entries")
    actor = db.relationship("User")

    def __repr__(self) -> str:
        return f"<ReturnHistory {self.id} {self.action}>"
