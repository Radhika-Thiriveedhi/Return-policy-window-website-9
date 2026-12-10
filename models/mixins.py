"""Reusable SQLAlchemy timestamp and soft-activation model mixins."""

from __future__ import annotations

from datetime import datetime, timezone

from extensions import db


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class TimestampMixin:
    """Adds non-null UTC created_at column."""

    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)


class MutableTimestampMixin(TimestampMixin):
    """Adds created_at and auto-updating updated_at UTC columns."""

    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )


class ActiveFlagMixin:
    """Adds active boolean toggle flag defaulting to True."""

    is_active = db.Column(db.Boolean, nullable=False, default=True)
