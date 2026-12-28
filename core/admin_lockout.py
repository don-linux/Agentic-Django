"""django-axes hooks that keep its lockout on the Django admin login only."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django.conf import settings

if TYPE_CHECKING:
    from django.http import HttpRequest


def is_outside_admin(
    request: HttpRequest, _credentials: dict[str, object] | None
) -> bool:
    """
    AXES_WHITELIST_CALLABLE: axes ignores every login attempt outside the admin.

    AXES_ONLY_ADMIN_SITE would skip the lockout there but still count the failures,
    which then lock the admin. See docs/security.md#admin-lockout.
    """
    return not request.path_info.startswith(f"/{settings.ADMIN_URL}")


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
