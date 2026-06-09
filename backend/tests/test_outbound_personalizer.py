"""Regression tests for Angle A — outbound personalizer (pure helpers)."""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.outbound_personalizer import _sanitize, _fallback_opener, MAX_OPENER_CHARS


def test_sanitize_strips_newlines_and_emojis():
    raw = "Hi there 👋\nWe supply trauma plates!!! 🦴\tFast delivery"
    out = _sanitize(raw)
    assert "\n" not in out and "\t" not in out
    assert "👋" not in out and "🦴" not in out
    assert "  " not in out  # whitespace collapsed


def test_sanitize_strips_wrapping_quotes():
    assert _sanitize('"As an ortho clinic, you need plates."') == "As an ortho clinic, you need plates."


def test_sanitize_caps_length_and_drops_dangling_word():
    long = "As Adilabad's orthopedic specialists you understand the importance of reliable trauma plates and joint replacement systems for optimal patient outcomes across your entire surgical and emergency department for"
    out = _sanitize(long)
    assert len(out) <= MAX_OPENER_CHARS
    # should not end on a dangling preposition
    assert not out.rstrip(".").lower().endswith(" for")
    assert out.endswith(".")


def test_fallback_opener_uses_category_for_ortho():
    profile = {"facility": "Tirumala Hospital", "type": "Orthopedic surgeon",
               "district": "Adilabad", "specialty": "orthopedic hospital"}
    out = _fallback_opener(profile)
    assert "Tirumala Hospital" in out
    assert "orthopedic" in out.lower()
    assert "\n" not in out


def test_fallback_opener_cardio_category():
    profile = {"facility": "Care Heart Centre", "type": "Cardiologist",
               "district": "Hyderabad", "specialty": "cardiac hospital"}
    out = _fallback_opener(profile)
    assert "cardiovascular" in out.lower()


def test_fallback_handles_missing_fields():
    out = _fallback_opener({})
    assert out  # never empty
    assert out.endswith(".")
