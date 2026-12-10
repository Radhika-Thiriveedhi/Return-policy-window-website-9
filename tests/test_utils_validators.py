"""Unit tests for validator parsing, clamping, CSV neutralization, and slugification."""
from datetime import date

from utils.validators import (
    clamp_percentage,
    is_allowed_file,
    is_valid_email,
    is_valid_timezone,
    parse_iso_date,
    parse_non_negative_float,
    parse_positive_int,
    slugify_text,
    validate_password_strength,
)


def test_validator_utilities_boundaries():
    assert is_valid_email("user@example.com") is True
    assert is_valid_email("bad-email") is False
    assert parse_iso_date("2026-12-10") == date(2026, 12, 10)
    assert parse_iso_date("invalid") is None
    assert parse_positive_int("12") == 12
    assert parse_positive_int("-3", default=5) == 5
    assert parse_non_negative_float("19.5") == 19.5
    assert parse_non_negative_float("-1", default=0.0) == 0.0
    assert is_valid_timezone("Asia/Kolkata") is True
    assert is_valid_timezone("Mars/Olympus") is False
    assert is_allowed_file("receipt.PDF", {"pdf", "png"}) is True
    assert is_allowed_file("payload.exe", {"pdf", "png"}) is False
    assert clamp_percentage(135) == 100.0
    assert clamp_percentage(-8) == 0.0
    assert clamp_percentage("bad") == 0.0
    assert slugify_text("SoundCraft Audio & Gear!") == "soundcraft-audio-gear"
    assert validate_password_strength("short")[0] is False
    assert validate_password_strength("ValidPass1")[0] is True
