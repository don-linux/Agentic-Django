"""
A request that races the end of its own session cannot bring the session back.

Ending a session from the session list runs in a transaction: its row is gone
for other connections only at the commit, while its cached copy goes at once.
A request with the ended token in between reads the row and caches it again,
and a cached copy alone signs the token in, missing from the session list.
Against PostgreSQL, each request on its own connection, as in production.
See docs/security.md#session-list.
"""

from __future__ import annotations

import threading
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from allauth.usersessions.models import UserSession
from django.core.cache.backends.base import DEFAULT_TIMEOUT
from django.core.cache.backends.locmem import LocMemCache
from django.db import connection
from django.db.models.signals import post_delete
from django.test import Client

from core.tests.accounts import log_in
from core.tests.accounts import verified_user

if TYPE_CHECKING:
    from collections.abc import Callable

SESSIONS_URL = "/_allauth/app/v1/auth/sessions"
ME_URL = "/api/v1/users/me/"
JOIN_TIMEOUT = 10


def _request_me(token: str, statuses: list[int]) -> None:
    try:
        statuses.append(Client().get(ME_URL, HTTP_X_SESSION_TOKEN=token).status_code)
    finally:
        connection.close()


def _two_sessions() -> tuple[str, str]:
    # The owner's, and another of the same account that someone stole.
    user = verified_user("owner@example.com")
    return log_in(user), log_in(user)


def _end_from_the_session_list(owner: str, during_end: Callable[[], None]) -> None:
    listed = Client().get(SESSIONS_URL, HTTP_X_SESSION_TOKEN=owner).json()["data"]
    (other,) = [session["id"] for session in listed if not session["is_current"]]

    def in_the_transaction(**_: object) -> None:
        # allauth deletes a UserSession row right after ending its session, in
        # the transaction of the sign-out.
        during_end()

    post_delete.connect(in_the_transaction, sender=UserSession, weak=False)
    try:
        response = Client().delete(
            SESSIONS_URL,
            {"sessions": [other]},
            content_type="application/json",
            HTTP_X_SESSION_TOKEN=owner,
        )
    finally:
        post_delete.disconnect(in_the_transaction, sender=UserSession)
    assert response.status_code == HTTPStatus.OK


@pytest.mark.django_db(transaction=True)
def test_a_request_before_the_commit_cannot_bring_an_ended_session_back() -> None:
    owner, stolen = _two_sessions()
    racer: list[int] = []

    def race() -> None:
        thread = threading.Thread(target=_request_me, args=(stolen, racer))
        thread.start()
        thread.join(JOIN_TIMEOUT)
        assert not thread.is_alive()

    _end_from_the_session_list(owner, race)

    # The racing request still saw the session: it started before the commit.
    assert racer == [HTTPStatus.OK]
    assert (
        Client().get(ME_URL, HTTP_X_SESSION_TOKEN=stolen).status_code
        == HTTPStatus.UNAUTHORIZED
    )


@pytest.mark.django_db(transaction=True)
def test_a_copy_cached_after_the_commit_from_a_read_before_it_is_dropped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner, stolen = _two_sessions()
    read_the_row = threading.Event()
    committed = threading.Event()
    racer: list[int] = []
    cache_set = LocMemCache.set

    def slow_set(
        self: LocMemCache,
        key: str,
        value: object,
        timeout: float | None = DEFAULT_TIMEOUT,
        version: int | None = None,
    ) -> None:
        # Only the racing request's copy of the session: it has read the row,
        # and caches it once the sign-out has committed and deleted every copy.
        if threading.current_thread() is thread and stolen in key:
            read_the_row.set()
            assert committed.wait(JOIN_TIMEOUT)
        cache_set(self, key, value, timeout, version)

    monkeypatch.setattr(LocMemCache, "set", slow_set)
    thread = threading.Thread(target=_request_me, args=(stolen, racer))

    def race() -> None:
        thread.start()
        assert read_the_row.wait(JOIN_TIMEOUT)

    _end_from_the_session_list(owner, race)
    committed.set()
    thread.join(JOIN_TIMEOUT)

    assert not thread.is_alive()
    # The racing request finds the row gone once its copy is cached: no session.
    assert racer == [HTTPStatus.UNAUTHORIZED]
    assert (
        Client().get(ME_URL, HTTP_X_SESSION_TOKEN=stolen).status_code
        == HTTPStatus.UNAUTHORIZED
    )
