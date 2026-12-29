"""
An account keeps at most USER_SESSION_LIMIT live sessions; a login past it ends
the oldest. See docs/security.md#session-list.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from allauth.usersessions.models import UserSession
from django.test import Client

from core.tests.accounts import log_in
from core.tests.accounts import verified_user

if TYPE_CHECKING:
    from pytest_django.fixtures import Settings

pytestmark = pytest.mark.django_db

ME_URL = "/api/v1/users/me/"
LIMIT = 4


@pytest.fixture(autouse=True)
def _limit(settings: Settings) -> None:
    settings.USER_SESSION_LIMIT = LIMIT


def _works(token: str) -> bool:
    status = Client().get(ME_URL, HTTP_X_SESSION_TOKEN=token).status_code
    return status == HTTPStatus.OK


def test_a_login_past_the_limit_ends_the_oldest_session() -> None:
    user = verified_user("many@example.com")

    oldest, *others = [log_in(user) for _ in range(LIMIT + 1)]

    assert not _works(oldest)
    assert all(_works(token) for token in others)
    assert UserSession.objects.filter(user=user).count() == LIMIT


def test_ended_sessions_do_not_count() -> None:
    user = verified_user("ended@example.com")
    kept = log_in(user)
    # Rows newer than it whose sessions have ended (expired, or flushed).
    for number in range(LIMIT):
        UserSession.objects.create(
            user=user, session_key=f"ended{number}", ip="127.0.0.1"
        )

    newest = log_in(user)

    assert _works(kept)
    assert _works(newest)


def test_another_accounts_sessions_are_left_alone() -> None:
    other = verified_user("other@example.com")
    other_tokens = [log_in(other) for _ in range(LIMIT)]
    user = verified_user("one@example.com")

    log_in(user)

    assert all(_works(token) for token in other_tokens)
