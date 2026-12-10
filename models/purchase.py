"""Purchase record with immutable return-policy snapshot."""

from __future__ import annotations

from datetime import datetime, timezone

from extensions import db

ITEM_CONDITIONS = (
    ("unopened", "Unopened / factory sealed"),
    ("tags_attached", "Unused with original tags attached"),
    ("opened_like_new", "Opened, gently inspected, like new"),
    ("used", "Used / signs of wear"),
    ("damaged", "Arrived damaged or defective"),
)


class Purchase(db.Model):
    """Customer purchase storing an immutable snapshot of the seller's policy."""

    __tablename__ = "purchases"

    id = db.Column(db.Integer, primary_key=True)
    reference_code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shops.id"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id"), nullable=False, index=True)
    policy_id = db.Column(
        db.Integer,
        db.ForeignKey("return_policies.id", ondelete="SET NULL"),
        nullable=True,
    )

    purchase_date = db.Column(db.Date, nullable=False, index=True)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    price = db.Column(db.Float, nullable=False, default=0.0)
    currency = db.Column(db.String(8), nullable=False, default="USD")
    order_number = db.Column(db.String(80), nullable=True)
    notes = db.Column(db.Text, nullable=True)

    # Current item condition & proof state
    item_condition = db.Column(db.String(32), nullable=False, default="tags_attached")
    has_original_packaging = db.Column(db.Boolean, nullable=False, default=True)
    tags_intact = db.Column(db.Boolean, nullable=False, default=True)
    is_damaged_or_defective = db.Column(db.Boolean, nullable=False, default=False)
    invoice_filename = db.Column(db.String(255), nullable=True)
    product_photo_filename = db.Column(db.String(255), nullable=True)

    # Immutable policy snapshot captured at purchase registration time
    snapshot_policy_title = db.Column(db.String(160), nullable=False, default="Standard Return Policy")
    snapshot_return_days = db.Column(db.Integer, nullable=False, default=7)
    snapshot_day_type = db.Column(db.String(20), nullable=False, default="calendar")
    snapshot_inclusive_deadline = db.Column(db.Boolean, nullable=False, default=True)
    snapshot_timezone = db.Column(db.String(64), nullable=False, default="Asia/Kolkata")
    snapshot_conditions = db.Column(db.Text, nullable=False, default="")
    snapshot_refund_type = db.Column(db.String(32), nullable=False, default="original_payment")
    snapshot_requires_receipt = db.Column(db.Boolean, nullable=False, default=True)
    snapshot_requires_original_packaging = db.Column(db.Boolean, nullable=False, default=True)
    snapshot_requires_unused = db.Column(db.Boolean, nullable=False, default=True)
    snapshot_restocking_fee_pct = db.Column(db.Float, nullable=False, default=0.0)
    computed_deadline_date = db.Column(db.Date, nullable=False, index=True)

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

    customer = db.relationship("User", back_populates="purchases")
    shop = db.relationship("Shop", back_populates="purchases")
    product = db.relationship("Product", back_populates="purchases")
    policy = db.relationship("ReturnPolicy")
    return_requests = db.relationship(
        "ReturnRequest",
        back_populates="purchase",
        cascade="all, delete-orphan",
        order_by="ReturnRequest.created_at.desc()",
    )
    history_entries = db.relationship(
        "ReturnHistory",
        back_populates="purchase",
        cascade="all, delete-orphan",
        order_by="ReturnHistory.action_date.desc()",
    )

    @property
    def total_amount(self) -> float:
        return round((self.price or 0.0) * (self.quantity or 1), 2)

    @property
    def condition_label(self) -> str:
        return dict(ITEM_CONDITIONS).get(self.item_condition, self.item_condition)

    @property
    def active_return_request(self):
        for req in self.return_requests:
            if req.status != "cancelled":
                return req
        return None

    def apply_policy_snapshot(self, policy) -> None:
        """Copy policy fields onto this purchase so later policy edits cannot mutate it."""
        self.policy_id = policy.id
        self.snapshot_policy_title = policy.title
        self.snapshot_return_days = policy.return_days
        self.snapshot_day_type = policy.day_type
        self.snapshot_inclusive_deadline = policy.inclusive_deadline
        self.snapshot_timezone = policy.timezone
        self.snapshot_conditions = policy.conditions
        self.snapshot_refund_type = policy.refund_type
        self.snapshot_requires_receipt = policy.requires_receipt
        self.snapshot_requires_original_packaging = policy.requires_original_packaging
        self.snapshot_requires_unused = policy.requires_unused
        self.snapshot_restocking_fee_pct = policy.restocking_fee_pct

    def __repr__(self) -> str:
        return f"<Purchase {self.reference_code} product={self.product_id}>"
