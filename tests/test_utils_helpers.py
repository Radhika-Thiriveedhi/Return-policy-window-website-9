"""Unit tests for currency formatting, dates, reference codes, and masking helpers."""
from datetime import date

from utils.helpers import format_money, format_short_date, generate_reference_code, mask_email_address, truncate_label


def test_formatting_and_display_helpers():
    assert format_money(149.5, "USD") == "$149.50"
    assert format_money(None, "INR") == "₹0.00"
    assert format_short_date(None) == "—"
    assert format_short_date(date(2026, 12, 10)) == "Dec 10, 2026"
    code = generate_reference_code("RET")
    assert code.startswith("RET-")
    assert truncate_label("Short", 20) == "Short"
    assert truncate_label("Very long merchant description string", 15).endswith("…")
    assert mask_email_address("ananya@example.com") == "an***@example.com"
    assert mask_email_address("bad") == ""



def test_truncate_label_and_currency_fallbacks():
    assert truncate_label(None, 10) == ""
    assert truncate_label("Abc", 2) == "A…"
    assert format_money(10, "UNKNOWN") == "$10.00"
    assert mask_email_address("a@b.io") == "a***@b.io"



def test_generate_reference_code_uniqueness():
    codes = {generate_reference_code("RW") for _ in range(25)}
    assert len(codes) == 25
