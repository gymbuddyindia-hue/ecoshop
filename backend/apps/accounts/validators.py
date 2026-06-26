"""Phone number handling for Indian mobile numbers.

Kept lenient and forgiving so rural users are not blocked by formatting: we
accept numbers with spaces, dashes, a leading 0, or a +91 / 91 country code, and
normalise everything to a bare 10-digit number beginning 6-9.
"""

from __future__ import annotations

import re

from django.core.exceptions import ValidationError

_NON_DIGITS = re.compile(r"\D")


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
