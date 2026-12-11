"""Input and upload validation helpers."""

from __future__ import annotations

import re
from datetime import date, datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def is_valid_email(value: str | None) -> bool:
    if not value:
        return False
    return bool(EMAIL_REGEX.match(value.strip()))


def validate_password_strength(password: str | None) -> tuple[bool, str]:
    """Ensure passwords meet practical baseline security requirements."""
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        return False, "Password must include at least one letter and one number."
    return True, ""


def parse_iso_date(raw_value: str | None) -> date | None:
    if not raw_value:
        return None
    try:
        return datetime.strptime(raw_value.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def parse_positive_int(raw_value: str | int | None, default: int | None = None) -> int | None:
    try:
        val = int(str(raw_value).strip())
        return val if val >= 0 else default
    except (TypeError, ValueError):
        return default


def parse_non_negative_float(raw_value: str | float | None, default: float | None = None) -> float | None:
    try:
        val = float(str(raw_value).strip())
        return val if val >= 0 else default
    except (TypeError, ValueError):
        return default


def is_valid_timezone(tz_name: str | None) -> bool:
    if not tz_name:
        return False
    try:
        ZoneInfo(tz_name.strip())
        return True
    except (ZoneInfoNotFoundError, ValueError):
        return False


def is_allowed_file(filename: str | None, allowed_extensions: set[str]) -> bool:
    if not filename or "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in allowed_extensions



def sanitize_csv_cell(value) -> str:
    """Escape spreadsheet formula trigger characters (=, +, -, @, tab, CR) cleanly."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text



def clamp_percentage(value: float | int | None, minimum: float = 0.0, maximum: float = 100.0) -> float:
    """Clamp a percentage value safely inside [minimum, maximum]."""
    try:
        num = float(value if value is not None else minimum)
    except (TypeError, ValueError):
        return float(minimum)
    return round(max(float(minimum), min(float(maximum), num)), 2)


def slugify_text(raw_text: str | None) -> str:
    """Convert display names into lowercase hyphen-separated slugs."""
    cleaned = re.sub(r"[^a-z0-9]+", "-", (raw_text or "").strip().lower())
    return cleaned.strip("-") or "item"



def is_past_or_today_iso(raw_date: str | None, reference_date: date | None = None) -> bool:
    """Confirm an ISO YYYY-MM-DD purchase date is valid and not in the future."""
    parsed = parse_iso_date(raw_date)
    if parsed is None:
        return False
    ref = reference_date or date.today()
    return parsed <= ref
