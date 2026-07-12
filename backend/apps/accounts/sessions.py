"""Revoking a user's active JWT sessions.

JWT is stateless, so the same account can be signed in on several devices at
once (each login mints its own access + refresh token pair). That is fine day to
day, but when a controller resets a password we must assume the old one is
compromised: every other device has to be signed out, not left running until its
refresh token happens to expire.

Blacklisting the user's outstanding refresh tokens does exactly that. Their
short-lived access tokens (5 min) age out on their own; no new pair can be minted
without the new password.
"""

from __future__ import annotations

from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)


def revoke_all_sessions(user) -> int:
    """Blacklist every outstanding refresh token for `user`.

    Returns the number of tokens newly blacklisted. Idempotent: tokens already
    blacklisted (or already expired and cleaned up) are skipped.
    """
    revoked = 0
    for token in OutstandingToken.objects.filter(user=user):
        _, created = BlacklistedToken.objects.get_or_create(token=token)
        if created:
            revoked += 1
    return revoked
