"""User account model supporting Customer, Shop Owner, and Admin roles."""

from __future__ import annotations

from datetime import datetime, timezone

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db, login_manager

VALID_ROLES = ("customer", "shop_owner", "admin")


class User(UserMixin, db.Model):
    """Platform user account."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(32), nullable=False, default="customer", index=True)
    timezone = db.Column(db.String(64), nullable=False, default="Asia/Kolkata")
    alert_lead_days = db.Column(db.Integer, nullable=False, default=3)
    phone = db.Column(db.String(32), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    shops = db.relationship(
        "Shop",
        back_populates="owner",
        cascade="all, delete-orphan",
        foreign_keys="Shop.owner_id",
    )
    purchases = db.relationship(
        "Purchase",
        back_populates="customer",
        cascade="all, delete-orphan",
        order_by="Purchase.purchase_date.desc()",
    )
    notifications = db.relationship(
        "Notification",
        back_populates="user",
        cascade="all, delete-orphan",
        order_by="Notification.created_at.desc()",
    )
    return_requests = db.relationship(
        "ReturnRequest",
        back_populates="customer",
        foreign_keys="ReturnRequest.user_id",
        order_by="ReturnRequest.created_at.desc()",
    )

    def set_password(self, raw_password: str) -> None:
        """Hash and store the user's password."""
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        """Verify a candidate password against the stored hash."""
        return check_password_hash(self.password_hash, raw_password)

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def is_shop_owner(self) -> bool:
        return self.role == "shop_owner"

    @property
    def is_customer(self) -> bool:
        return self.role == "customer"

    def __repr__(self) -> str:
        return f"<User {self.id} {self.email} ({self.role})>"


@login_manager.user_loader
def load_user(user_id: str) -> User | None:
    """Reload a user object from the user ID stored in the session."""
    if not user_id or not user_id.isdigit():
        return None
    return db.session.get(User, int(user_id))
