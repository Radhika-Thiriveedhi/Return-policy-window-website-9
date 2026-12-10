"""Product catalog model."""

from __future__ import annotations

from datetime import datetime, timezone

from extensions import db


class Product(db.Model):
    """Product listed under a seller shop."""

    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shops.id"), nullable=False, index=True)
    product_name = db.Column(db.String(180), nullable=False, index=True)
    category = db.Column(db.String(80), nullable=False, default="General")
    sku = db.Column(db.String(64), nullable=True)
    unit_price = db.Column(db.Float, nullable=False, default=0.0)
    description = db.Column(db.Text, nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    shop = db.relationship("Shop", back_populates="products")
    policies = db.relationship("ReturnPolicy", back_populates="product")
    purchases = db.relationship("Purchase", back_populates="product")

    def __repr__(self) -> str:
        return f"<Product {self.id} {self.product_name}>"
