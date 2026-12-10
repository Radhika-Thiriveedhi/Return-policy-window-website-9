"""Shop / Seller model."""

from __future__ import annotations

from datetime import datetime, timezone

from extensions import db


class Shop(db.Model):
    """Seller storefront registered by a shop owner or logged by a customer."""

    __tablename__ = "shops"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    shop_name = db.Column(db.String(150), nullable=False, index=True)
    contact = db.Column(db.String(180), nullable=False)
    support_email = db.Column(db.String(180), nullable=True)
    support_phone = db.Column(db.String(40), nullable=True)
    website_url = db.Column(db.String(255), nullable=True)
    return_address = db.Column(db.Text, nullable=True)
    category = db.Column(db.String(80), nullable=False, default="General Retail")
    default_timezone = db.Column(db.String(64), nullable=False, default="Asia/Kolkata")
    is_verified = db.Column(db.Boolean, nullable=False, default=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    owner = db.relationship("User", back_populates="shops", foreign_keys=[owner_id])
    products = db.relationship(
        "Product", back_populates="shop", cascade="all, delete-orphan"
    )
    policies = db.relationship(
        "ReturnPolicy",
        back_populates="shop",
        cascade="all, delete-orphan",
        order_by="ReturnPolicy.created_at.desc()",
    )
    purchases = db.relationship("Purchase", back_populates="shop")
    return_requests = db.relationship("ReturnRequest", back_populates="shop")

    @property
    def active_policies(self):
        return [p for p in self.policies if p.is_active]

    @property
    def default_policy(self):
        """Return the shop's active default policy or first active shop-wide policy."""
        active = self.active_policies
        for p in active:
            if p.is_default and p.product_id is None:
                return p
        for p in active:
            if p.product_id is None:
                return p
        return active[0] if active else None

    def __repr__(self) -> str:
        return f"<Shop {self.id} {self.shop_name}>"
