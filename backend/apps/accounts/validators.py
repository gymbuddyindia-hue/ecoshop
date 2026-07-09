"""Input handling for auth fields: phone normalisation and name sanitisation.

Phone handling is kept lenient and forgiving so rural users are not blocked by
formatting: we accept numbers with spaces, dashes, a leading 0, or a +91 / 91
country code, and normalise everything to a bare 10-digit number beginning 6-9.
"""

from __future__ import annotations

import re

from django.core.exceptions import ValidationError

_NON_DIGITS = re.compile(r"\D")
_HTML_TAG = re.compile(r"<[^>]*>")
# Control characters (incl. NUL) that have no business in a display name.
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")
# Characters usable for HTML/JS injection if the name is ever rendered raw.
_MARKUP_CHARS = re.compile(r"[<>{}\\`]")

MAX_NAME_LENGTH = 100


def sanitize_name(raw: str) -> str:
    """Server-side sanitisation for display names (never trust the client).

    Strips HTML/script tags, control characters, and markup-significant
    characters, collapses whitespace, and caps the length. Returns "" for
    anything that sanitises away to nothing.
    """
    if not raw:
        return ""
    value = _HTML_TAG.sub("", raw)
    value = _CONTROL_CHARS.sub("", value)
    value = _MARKUP_CHARS.sub("", value)
    value = " ".join(value.split())  # collapse runs of whitespace
    return value[:MAX_NAME_LENGTH].strip()


def normalize_phone(raw: str) -> str:
    """Return a clean 10-digit Indian mobile number, or raise ValidationError."""
    if not raw:
        raise ValidationError("Mobile number is required.")

    digits = _NON_DIGITS.sub("", raw)

    # Strip a country code (+91 / 91) or a trunk 0 prefix.
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]

    if len(digits) != 10 or digits[0] not in "6789":
        raise ValidationError(
            "Enter a valid 10-digit Indian mobile number."
        )
    return digits
