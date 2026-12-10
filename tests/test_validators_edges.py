"""Boundary edge-case tests for date, int, float, email, and filename validators."""
from utils.validators import (
    is_allowed_file,
    is_valid_email,
    parse_iso_date,
    parse_non_negative_float,
    parse_positive_int,
    slugify_text,
)


def test_parser_none_and_whitespace_inputs():
    assert parse_iso_date(None) is None
    assert parse_iso_date("   ") is None
    assert parse_positive_int(" 0 ") == 0
    assert parse_positive_int("abc", default=9) == 9
    assert parse_non_negative_float("0.0") == 0.0
    assert parse_non_negative_float("nan_bad", default=1.5) == 1.5
    assert is_valid_email(None) is False
    assert is_allowed_file("noextension", {"pdf"}) is False
    assert slugify_text("   ") == "item"



def test_slugify_handles_punctuation_clusters():
    assert slugify_text("---Hello___World!!---") == "hello-world"
