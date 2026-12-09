"""An error an operation does not handle answers the same status with DEBUG on.

Ninja's default exception handler answers a text/plain 500 with DEBUG on and
re-raises with it off (ninja/errors.py, _default_exception). The API re-raises
always (core.api.exceptions), so Django answers either way: a
SuspiciousOperation is 400, anything else 500, both in JSON on /api/
(ApiJsonErrorMiddleware with DEBUG on), and ATOMIC_REQUESTS rolls back.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from django.test import Client

from core.tests.accounts import token_for

if TYPE_CHECKING:
    from apps.users.models import User

# transaction=True: the request's own atomic block is the outermost one, as on
# a server, so a rollback leaves nothing behind.
pytestmark = pytest.mark.django_db(transaction=True)

ME = "/api/v1/users/me/"


def _client(user: User) -> Client:
    return Client(
        raise_request_exception=False, headers={"X-Session-Token": token_for(user)}
    )
