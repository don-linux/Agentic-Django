"""The id a session list shows for a session: a keyed hash of its session key."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.utils.crypto import salted_hmac

if TYPE_CHECKING:
    from allauth.usersessions.models import UserSession

_SALT = "apps.users.session_ids"
# 128 bits of the SHA-256: no collision between one account's sessions, and a
# short id for a client to send back.
_LENGTH = 32


def session_public_id(session: UserSession) -> str:
    """
    A stable id for the session that no one can derive from its session key.

    The session key is the credential of the app client (X-Session-Token), so it
    never leaves the server in a list. HMAC with SECRET_KEY: rotating the key
    changes the ids, as it ends every session that has no fallback key.
    """
    return salted_hmac(_SALT, session.session_key, algorithm="sha256").hexdigest()[
        :_LENGTH
    ]
