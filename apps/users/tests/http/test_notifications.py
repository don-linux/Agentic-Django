"""The account's address hears of every change to its password or addresses.

A takeover with a stolen session and the password (reauthentication) would
otherwise add an address, make it primary and drop the old one without the
owner seeing a word. See docs/auth/threat-model.md#email-change.
"""

from __future__ import annotations

import re
from datetime import UTC
from datetime import datetime
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.core import mail
from django.test import Client
from django.utils import timezone

from core.tests.accounts import CODE
from core.tests.accounts import log_in
from core.tests.accounts import verified_user
from core.tests.credentials import PASSWORD

if TYPE_CHECKING:
    from pytest_django.fixtures import Settings

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("no_email_rate_limits")]

REAUTH_URL = "/_allauth/app/v1/auth/reauthenticate"
EMAIL_URL = "/_allauth/app/v1/account/email"
VERIFY_URL = "/_allauth/app/v1/auth/email/verify"
CHANGE_URL = "/_allauth/app/v1/account/password/change"
RESET_REQUEST_URL = "/_allauth/app/v1/auth/password/request"
RESET_CONFIRM_URL = "/_allauth/app/v1/auth/password/reset"
NEW_PASSWORD = f"{PASSWORD}-changed"
OWNER = "owner@example.com"
ADDED = "added@example.com"
ATTACKER_AGENT = "Call +1 555 0100 to keep your account"


def _to(address: str) -> list[mail.EmailMessage]:
    return [m for m in mail.outbox if address in m.to]


def _code(address: str) -> str:
    for message in reversed(_to(address)):
        if match := CODE.search(str(message.body)):
            return match.group(1)
    raise AssertionError(address)


def _reauthenticated_client() -> Client:
    client = Client(
        headers={
            "User-Agent": ATTACKER_AGENT,
            "X-Session-Token": log_in(verified_user(OWNER)),
        },
    )
    reauth = client.post(
        REAUTH_URL, {"password": PASSWORD}, content_type="application/json"
    )
    assert reauth.status_code == HTTPStatus.OK, reauth.content
    return client


def _assert_notification(message: mail.EmailMessage, subject: str) -> None:
    body = str(message.body)
    assert message.subject == f"[Project] {subject}"
    assert "IP address 127.0.0.1" in body
    assert "reset your password in the app" in body
    # The user agent is the client's own text: it never reaches the email.
    assert ATTACKER_AGENT not in body
    assert not CODE.search(body)


def test_a_verified_new_address_is_announced_to_the_primary_address() -> None:
    client = _reauthenticated_client()
    client.post(EMAIL_URL, {"email": ADDED}, content_type="application/json")
    code = _code(ADDED)
    mail.outbox.clear()

    # With codes, allauth adds the address once its code is verified.
    verified = client.post(VERIFY_URL, {"key": code}, content_type="application/json")

    assert verified.status_code == HTTPStatus.OK, verified.content
    [notice] = _to(OWNER)
    _assert_notification(notice, "An email address was added to your account")
    assert ADDED in str(notice.body)
    # A reset alone leaves the address, which can reset the password again.
    assert "remove every email address" in str(notice.body)
    assert _to(ADDED) == []


def test_a_takeover_through_a_new_primary_address_reaches_the_old_one() -> None:
    client = _reauthenticated_client()
    client.post(EMAIL_URL, {"email": ADDED}, content_type="application/json")
    client.post(VERIFY_URL, {"key": _code(ADDED)}, content_type="application/json")
    mail.outbox.clear()

    primary = client.patch(
        EMAIL_URL, {"email": ADDED, "primary": True}, content_type="application/json"
    )
    removed = client.delete(
        EMAIL_URL, {"email": OWNER}, content_type="application/json"
    )

    assert primary.status_code == removed.status_code == HTTPStatus.OK
    [changed] = _to(OWNER)
    _assert_notification(changed, "Your email address was changed")
    assert f"from {OWNER} to {ADDED}" in str(changed.body)
    [deleted] = _to(ADDED)
    _assert_notification(deleted, "An email address was removed from your account")
    assert OWNER in str(deleted.body)


def test_a_password_change_is_announced() -> None:
    client = Client(
        headers={
            "User-Agent": ATTACKER_AGENT,
            "X-Session-Token": log_in(verified_user(OWNER)),
        },
    )

    changed = client.post(
        CHANGE_URL,
        {"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        content_type="application/json",
    )

    assert changed.status_code == HTTPStatus.OK, changed.content
    [notice] = _to(OWNER)
    _assert_notification(notice, "Your password was changed")


def test_a_password_reset_is_announced() -> None:
    verified_user(OWNER)
    client = Client(headers={"User-Agent": ATTACKER_AGENT})
    requested = client.post(
        RESET_REQUEST_URL, {"email": OWNER}, content_type="application/json"
    )
    code = _code(OWNER)
    mail.outbox.clear()

    reset = client.post(
        RESET_CONFIRM_URL,
        {"key": code, "password": NEW_PASSWORD},
        content_type="application/json",
        HTTP_X_SESSION_TOKEN=requested.json()["meta"]["session_token"],
    )

    assert reset.status_code == HTTPStatus.UNAUTHORIZED, reset.content
    [notice] = _to(OWNER)
    _assert_notification(notice, "Your password was reset")


def _password_change_notice(*, headers: dict[str, str] | None = None) -> str:
    client = Client(
        headers={
            "X-Session-Token": log_in(verified_user(OWNER)),
            **(headers or {}),
        },
    )
    changed = client.post(
        CHANGE_URL,
        {"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        content_type="application/json",
    )
    assert changed.status_code == HTTPStatus.OK, changed.content
    [notice] = _to(OWNER)
    return str(notice.body)


@pytest.mark.parametrize(
    ("trusted_proxies", "forwarded_for", "shown"),
    [
        # Nobody vouches for the header: the client wrote it.
        (0, "198.51.100.9", "127.0.0.1"),
        # nginx appended the address it saw after whatever the client sent.
        (1, "198.51.100.9, 203.0.113.7", "203.0.113.7"),
    ],
    ids=["header not trusted", "one trusted proxy"],
)
def test_the_notice_names_the_address_the_trusted_proxy_saw(
    settings: Settings,
    trusted_proxies: int,
    forwarded_for: str,
    shown: str,
) -> None:
    settings.ALLAUTH_TRUSTED_PROXY_COUNT = trusted_proxies

    body = _password_change_notice(headers={"X-Forwarded-For": forwarded_for})

    assert f"from IP address {shown} on" in body
    assert "198.51.100.9" not in body


def test_the_notice_gives_the_time_in_utc_whatever_the_server_time_zone(
    settings: Settings,
) -> None:
    # +05:30: a local time would differ in the hour and in the minutes.
    settings.TIME_ZONE = "Asia/Kolkata"
    before = timezone.now().replace(second=0, microsecond=0)

    body = _password_change_notice()

    match = re.search(r"on (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) UTC\.", body)
    assert match, body
    shown = datetime.strptime(match.group(1), "%Y-%m-%d %H:%M").replace(tzinfo=UTC)
    assert before <= shown <= timezone.now()


def test_an_address_with_an_ampersand_is_written_as_typed() -> None:
    # A plain-text email is not HTML: "&amp;" would be wrong in it.
    address = "r&d@example.com"
    client = _reauthenticated_client()
    client.post(EMAIL_URL, {"email": address}, content_type="application/json")
    code = _code(address)
    mail.outbox.clear()

    client.post(VERIFY_URL, {"key": code}, content_type="application/json")

    [notice] = _to(OWNER)
    assert f"The address {address} was added" in str(notice.body)
