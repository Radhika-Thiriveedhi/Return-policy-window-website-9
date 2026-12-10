"""User notification model."""

from __future__ import annotations

from datetime import datetime, timezone

from extensions import db


class Notification(db.Model):
    """In-app deadline and return-status notification."""

    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    purchase_id = db.Column(db.Integer, db.ForeignKey("purchases.id"), nullable=True, index=True)
    return_request_id = db.Column(
        db.Integer, db.ForeignKey("return_requests.id"), nullable=True, index=True
    )
    category = db.Column(db.String(40), nullable=False, default="system")
    title = db.Column(db.String(160), nullable=False)
    message = db.Column(db.Text, nullable=False)
    link_url = db.Column(db.String(255), nullable=True)
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    user = db.relationship("User", back_populates="notifications")
    purchase = db.relationship("Purchase")
    return_request = db.relationship("ReturnRequest")

    def __repr__(self) -> str:
        return f"<Notification {self.id} user={self.user_id} read={self.is_read}>"
