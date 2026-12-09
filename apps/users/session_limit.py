"""
An account keeps at most USER_SESSION_LIMIT sessions: a login past it ends the
oldest.

allauth.usersessions reads every session row of the user at each allauth login
and at each read of the session list, one query per session, and allauth has no
setting that bounds them. Without a limit, anyone with an account could make
each of its logins cost as many queries as logins they ever made in the last two
weeks. This receiver runs after allauth's own (allauth.usersessions comes first
in INSTALLED_APPS), which has already dropped the rows of ended sessions and
recorded the new one, so only live sessions count and the new one is the newest.
See docs/security.md#session-list.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from allauth.account.signals import user_logged_in
from allauth.usersessions.models import UserSession
from django.conf import settings

from apps.users.services import sessions_end

if TYPE_CHECKING:
    from django.contrib.auth.base_user import AbstractBaseUser


def _on_login(*, user: AbstractBaseUser, **_: object) -> None:
    newest_first = UserSession.objects.filter(user_id=user.pk).order_by("-created_at")
    ended = list(
        newest_first.values_list("pk", flat=True)[settings.USER_SESSION_LIMIT :]
    )
    if ended:
        sessions_end(sessions=UserSession.objects.filter(pk__in=ended))


def connect_receivers() -> None:
    """Connect the receiver above (UsersConfig.ready); the uid makes it idempotent."""
    user_logged_in.connect(_on_login, dispatch_uid="user_session_limit")
