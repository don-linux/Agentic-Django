"""
The session list names a session by an opaque id, never by a row's integer key.

docs/DECISIONS.md#accounts-and-data: an integer primary key shows how many rows the
table has and how fast it grows, and for UserSession that is every login of every
account. The payload and the errors are allauth's (docs/security.md#session-list).
"""

from __future__ import annotations

import re
from http import HTTPStatus
from typing import TYPE_CHECKING
from typing import Any

import pytest
from allauth.usersessions.models import UserSession
from django.test import Client

from core.tests.accounts import log_in
from core.tests.accounts import verified_user

if TYPE_CHECKING:
    from pytest_django import DjangoAssertNumQueries
    from pytest_django.fixtures import Settings

pytestmark = pytest.mark.django_db

SESSIONS_URL = "/_allauth/app/v1/auth/sessions"
ME_URL = "/api/v1/users/me/"
OPAQUE_ID = re.compile(r"[0-9a-f]{32}")


def _client(token: str) -> Client:
    return Client(headers={"X-Session-Token": token})


def _delete(client: Client, body: object) -> tuple[int, dict[str, Any]]:
    """Send a DELETE with a JSON body; return its status and its JSON body."""
    response = client.delete(SESSIONS_URL, body, content_type="application/json")
    return response.status_code, response.json()


def _error(client: Client, body: object) -> dict[str, Any]:
    """The one error of a DELETE that allauth answers 400."""
    status, content = _delete(client, body)
    assert status == HTTPStatus.BAD_REQUEST
    assert content["status"] == HTTPStatus.BAD_REQUEST
    [error] = content["errors"]
    return error


def test_an_id_is_opaque_stable_and_not_the_row_key_or_the_token() -> None:
    user = verified_user("opaque@example.com")
    tokens = [log_in(user), log_in(user)]
    client = _client(tokens[0])

    first = client.get(SESSIONS_URL).json()["data"]
    second = client.get(SESSIONS_URL).json()["data"]

    ids = [session["id"] for session in first]
    assert len(set(ids)) == len(tokens)
    assert ids == [session["id"] for session in second]
    assert all(OPAQUE_ID.fullmatch(session_id) for session_id in ids)
    row_keys = {str(pk) for pk in UserSession.objects.values_list("pk", flat=True)}
    assert not row_keys & set(ids)
    assert not set(tokens) & set(ids)


def test_a_session_keeps_its_id_when_another_one_is_added_or_ended() -> None:
    user = verified_user("keeps@example.com")
    client = _client(log_in(user))
    [mine] = client.get(SESSIONS_URL).json()["data"]
    other = log_in(user)

    both = {s["id"]: s for s in client.get(SESSIONS_URL).json()["data"]}
    assert both[mine["id"]]["is_current"] is True
    [other_id] = [s["id"] for s in both.values() if not s["is_current"]]
    status, _ = _delete(client, {"sessions": [other_id]})

    assert status == HTTPStatus.OK
    assert [s["id"] for s in client.get(SESSIONS_URL).json()["data"]] == [mine["id"]]
    assert _client(other).get(ME_URL).status_code == HTTPStatus.UNAUTHORIZED


def test_an_integer_row_key_is_no_longer_an_id() -> None:
    user = verified_user("rowkey@example.com")
    laptop = log_in(user)
    client = _client(log_in(user))
    # The app client's token is its session key (allauth headless).
    [row] = UserSession.objects.filter(user=user, session_key=laptop).values_list(
        "pk", flat=True
    )

    error = _error(client, {"sessions": [row]})

    assert error["code"] == "invalid_choice"
    assert error["param"] == "sessions"
    assert _client(laptop).get(ME_URL).status_code == HTTPStatus.OK


def test_another_users_id_is_refused_and_their_session_lives() -> None:
    mine = _client(log_in(verified_user("mine@example.com")))
    theirs = log_in(verified_user("theirs@example.com"))
    [their_id] = [s["id"] for s in _client(theirs).get(SESSIONS_URL).json()["data"]]

    error = _error(mine, {"sessions": [their_id]})

    assert error["code"] == "invalid_choice"
    assert _client(theirs).get(ME_URL).status_code == HTTPStatus.OK


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({}, "required"),
        ({"sessions": []}, "required"),
        ({"sessions": "a" * 32}, "invalid_list"),
        ({"sessions": ["0" * 32]}, "invalid_choice"),
    ],
)
def test_a_bad_selection_is_a_400_with_allauths_shape(
    body: dict[str, object], code: str
) -> None:
    client = _client(log_in(verified_user("bad@example.com")))

    error = _error(client, body)

    assert (error["code"], error["param"]) == (code, "sessions")
    assert error["message"]
    assert client.get(ME_URL).status_code == HTTPStatus.OK


def test_a_delete_with_no_body_is_the_same_400_as_an_empty_selection() -> None:
    client = _client(log_in(verified_user("nobody@example.com")))

    response = client.delete(SESSIONS_URL)

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["errors"][0]["code"] == "required"


def test_ending_the_current_session_signs_the_caller_out() -> None:
    token = log_in(verified_user("self@example.com"))
    client = _client(token)
    [mine] = client.get(SESSIONS_URL).json()["data"]

    status, content = _delete(client, {"sessions": [mine["id"]]})

    assert status == HTTPStatus.UNAUTHORIZED
    assert content["meta"]["is_authenticated"] is False
    assert _client(token).get(ME_URL).status_code == HTTPStatus.UNAUTHORIZED
    assert not UserSession.objects.filter(session_key=token).exists()


def test_an_anonymous_caller_gets_the_authentication_flows() -> None:
    assert Client().get(SESSIONS_URL).status_code == HTTPStatus.UNAUTHORIZED
    status, _ = _delete(Client(), {"sessions": []})
    assert status == HTTPStatus.UNAUTHORIZED


@pytest.mark.parametrize("tracked", [False, True])
def test_last_seen_is_listed_only_when_allauth_tracks_it(
    settings: Settings, *, tracked: bool
) -> None:
    settings.USERSESSIONS_TRACK_ACTIVITY = tracked
    client = _client(log_in(verified_user("tracked@example.com")))

    content = client.get(SESSIONS_URL).json()
    [session] = content["data"]

    assert content["status"] == HTTPStatus.OK
    # A timestamp, like created_at, when listed.
    assert (type(session.get("last_seen_at")) is float) is tracked
    assert set(session) - {"last_seen_at"} == {
        "user_agent",
        "ip",
        "created_at",
        "is_current",
        "id",
    }


def test_list_budget(django_assert_num_queries: DjangoAssertNumQueries) -> None:
    client = _client(log_in(verified_user("budget-list@example.com")))

    # The user, their session rows, and the user once more for the one live
    # session allauth's purge checks: one such query per live session, which
    # USER_SESSION_LIMIT bounds (docs/security.md#session-list).
    with django_assert_num_queries(3):
        client.get(SESSIONS_URL)


def test_delete_budget(django_assert_num_queries: DjangoAssertNumQueries) -> None:
    user = verified_user("budget-delete@example.com")
    other = log_in(user)
    client = _client(log_in(user))
    [other_id] = [
        s["id"] for s in client.get(SESSIONS_URL).json()["data"] if not s["is_current"]
    ]

    # The user and their rows, ending the session in one savepoint (its row, the
    # stored session, both deletes), then the list: the rows and the user again.
    with django_assert_num_queries(10):
        client.delete(
            SESSIONS_URL, {"sessions": [other_id]}, content_type="application/json"
        )

    assert _client(other).get(ME_URL).status_code == HTTPStatus.UNAUTHORIZED
