"""Return policy model."""

from __future__ import annotations

from datetime import datetime, timezone

from extensions import db

REFUND_TYPES = (
    ("original_payment", "Original payment method"),
    ("store_credit", "Store credit / voucher"),
    ("exchange_only", "Exchange / replacement only"),
    ("non_returnable", "Non-returnable (final sale)"),
)

DAY_TYPES = (
    ("calendar", "Calendar days"),
    ("business", "Business days (Mon-Fri)"),
)


class ReturnPolicy(db.Model):
    """Seller return policy rules applicable to a shop or specific product."""

    __tablename__ = "return_policies"

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shops.id"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=True, index=True)
    title = db.Column(db.String(160), nullable=False, default="Standard Return Policy")
    category_scope = db.Column(db.String(80), nullable=True)
    return_days = db.Column(db.Integer, nullable=False, default=7)
    day_type = db.Column(db.String(20), nullable=False, default="calendar")
    inclusive_deadline = db.Column(db.Boolean, nullable=False, default=True)
    timezone = db.Column(db.String(64), nullable=False, default="Asia/Kolkata")
    conditions = db.Column(
        db.Text,
        nullable=False,
        default="Item must be unused with original tags and packaging intact.",
    )
    refund_type = db.Column(db.String(32), nullable=False, default="original_payment")
    requires_receipt = db.Column(db.Boolean, nullable=False, default=True)
    requires_original_packaging = db.Column(db.Boolean, nullable=False, default=True)
    requires_unused = db.Column(db.Boolean, nullable=False, default=True)
    restocking_fee_pct = db.Column(db.Float, nullable=False, default=0.0)
    is_default = db.Column(db.Boolean, nullable=False, default=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    version = db.Column(db.Integer, nullable=False, default=1)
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

    shop = db.relationship("Shop", back_populates="policies")
    product = db.relationship("Product", back_populates="policies")

    @property
    def refund_type_label(self) -> str:
        mapping = dict(REFUND_TYPES)
        return mapping.get(self.refund_type, self.refund_type.replace("_", " ").title())

    @property
    def day_type_label(self) -> str:
        mapping = dict(DAY_TYPES)
        return mapping.get(self.day_type, self.day_type.title())

    def __repr__(self) -> str:
        return f"<ReturnPolicy {self.id} {self.title} ({self.return_days} {self.day_type}d)>"
