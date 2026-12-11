"""Shared formatting, constants, and security helper utilities."""

from __future__ import annotations

import secrets
from datetime import date, datetime
from urllib.parse import urljoin, urlparse

from flask import request

CURRENCY_SYMBOLS = {
    "USD": "$",
    "INR": "₹",
    "EUR": "€",
    "GBP": "£",
    "AED": "AED ",
}

TIMEZONE_CHOICES = [
    ("Asia/Kolkata", "India Standard Time (Asia/Kolkata)"),
    ("America/New_York", "US Eastern (America/New_York)"),
    ("America/Chicago", "US Central (America/Chicago)"),
    ("America/Los_Angeles", "US Pacific (America/Los_Angeles)"),
    ("Europe/London", "UK / GMT (Europe/London)"),
    ("Europe/Berlin", "Central Europe (Europe/Berlin)"),
    ("Asia/Dubai", "UAE Gulf (Asia/Dubai)"),
    ("Asia/Singapore", "Singapore (Asia/Singapore)"),
    ("UTC", "Coordinated Universal Time (UTC)"),
]

CATEGORY_CHOICES = [
    "Electronics",
    "Footwear",
    "Apparel & Fashion",
    "Bags & Travel",
    "Home & Desk",
    "Kitchen & Appliances",
    "Beauty & Personal Care",
    "Accessories",
    "General Retail",
]


def format_money(amount: float | int | None, currency: str = "USD") -> str:
    value = float(amount or 0.0)
    symbol = CURRENCY_SYMBOLS.get((currency or "USD").upper(), "$")
    return f"{symbol}{value:,.2f}"


def format_short_date(d: date | datetime | None) -> str:
    if d is None:
        return "—"
    return d.strftime("%b %d, %Y")


def generate_reference_code(prefix: str = "RW") -> str:
    year = datetime.now().year
    token = secrets.token_hex(2).upper()
    digits = secrets.randbelow(9000) + 1000
    return f"{prefix}-{year}-{digits}{token}"


def is_safe_redirect_url(target: str | None) -> bool:
    """Allow only local relative redirects without protocol-relative or backslash tricks."""
    if not target:
        return False
    cleaned = target.strip()
    if not cleaned or cleaned.startswith("//") or "\\" in cleaned:
        return False
    parsed_raw = urlparse(cleaned)
    if parsed_raw.scheme or parsed_raw.netloc:
        return False
    ref_url = urlparse(request.host_url)
    test_url = urlparse(urljoin(request.host_url, cleaned))
    return test_url.scheme in ("http", "https") and ref_url.netloc == test_url.netloc



def truncate_label(text: str | None, max_len: int = 48) -> str:
    """Shorten long titles gracefully with an ellipsis."""
    val = (text or "").strip()
    if len(val) <= max_len:
        return val
    return val[: max(1, max_len - 1)].rstrip() + "…"


def mask_email_address(email: str | None) -> str:
    """Mask local-part characters of an email address for diagnostic displays."""
    if not email or "@" not in email:
        return ""
    local, domain = email.split("@", 1)
    prefix = local[:2] if len(local) >= 2 else local[:1]
    return f"{prefix}***@{domain}"



def format_currency_total(values: list[float | int | None], currency: str = "USD") -> str:
    """Aggregate optional numeric values safely and return formatted currency string."""
    total = sum(float(v or 0.0) for v in (values or []))
    return format_money(total, currency)
