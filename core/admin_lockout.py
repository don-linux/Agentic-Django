"""django-axes hooks that keep its lockout on the Django admin login only."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.urls import NoReverseMatch
from django.urls import reverse

if TYPE_CHECKING:
    from django.http import HttpRequest


def is_outside_admin(
    request: HttpRequest, _credentials: dict[str, object] | None
) -> bool:
    """
    AXES_WHITELIST_CALLABLE: axes ignores every login attempt outside the admin.

    Without it, axes counts those failures and can lock the admin. See
    docs/security.md#admin-lockout.
    """
    try:
        admin_prefix = reverse("admin:index")
    except NoReverseMatch:
        return True
    return not request.path.startswith(admin_prefix)


def lockout_username(
    request: HttpRequest, credentials: dict[str, object] | None
) -> str:
    """
    AXES_USERNAME_CALLABLE: one failure count per address, in any letter case.

    allauth's backend signs in STAFF@example.com as staff@example.com, but axes
    counts the name as typed, so each spelling would get its own five attempts.
    """
    username = (credentials or request.POST).get("username")
    return str(username or "").lower()
