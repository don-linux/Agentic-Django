"""
Optional Sentry error reporting, with PII off and credentials scrubbed.

What the SDK collects is set by data_collection; scrub_event (before_send) and
scrub_span (before_send_span) are the last filter before anything leaves the
process. See docs/security.md#error-tracking.
"""

from __future__ import annotations

import logging
import re
from typing import Any

import sentry_sdk
from sentry_sdk.integrations.celery import CeleryIntegration
from sentry_sdk.integrations.django import DjangoIntegration
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.integrations.redis import RedisIntegration

FILTERED = "[Filtered]"
# Lowercase header names. Add every new custom auth or secret header here.
SENSITIVE_HEADERS = frozenset(
    {
        "x-session-token",
        "x-email-verification-key",
        "x-password-reset-key",
        "authorization",
        "cookie",
        "x-csrftoken",
    },
)
SENSITIVE_KEYS = frozenset(
    {
        "password",
        "password1",
        "password2",
        "current_password",
        "new_password",
        "code",
        "key",
        "token",
        "session_token",
        "secret",
    },
)
# A name that contains one of these holds a secret, in any part of an event.
SENSITIVE_NAME_PARTS = ("password", "token", "secret")
# Names that hold a secret or tell who a client is, matched whole and ignoring case
# in any part of an event: the denylists of sentry-sdk's own scrubber (which the SDK
# no longer ships), spelled with underscores and hyphens, plus the headers and body
# fields above.
SENSITIVE_NAMES = (
    frozenset(
        {
            "passwd",
            "api_key",
            "apikey",
            "auth",
            "credentials",
            "mysql_pwd",
            "privatekey",
            "private_key",
            "session",
            "csrftoken",
            "sessionid",
            "x_csrftoken",
            "x_forwarded_for",
            "x-forwarded-for",
            "x_real_ip",
            "x-real-ip",
            "set_cookie",
            "set-cookie",
            "proxy-authorization",
            "x_api_key",
            "x-api-key",
            "csrf",
            "_csrf",
            "csrf_token",
            "_csrf_token",
            "_xsrf",
            "xsrf-token",
            "aiohttp_session",
            "_session",
            "user_session",
            "connect.sid",
            "phpsessid",
            "symfony",
            "ip_address",
            "remote_addr",
        },
    )
    | SENSITIVE_KEYS
    | SENSITIVE_HEADERS
)
# The terms that tell who or where a client is, on top of the credentials that
# sentry-sdk always filters in headers, cookies, query strings and local variables
# (auth, token, secret, password, key, session, csrf...). They are the ones the
# SDK's migration guide gives for PII off.
CLIENT_ADDRESS_TERMS = ["forwarded", "-ip", "remote-", "via", "-user"]
# The credentials of a URL (redis://:<password>@host, https://<user>:<password>@host).
# They end at the last "@" before the path, so an email address in a path stays.
URL_CREDENTIALS = re.compile(r"\b([a-z][a-z0-9+.-]*://)[^\s/?#]*@", re.IGNORECASE)
# Sentry's own bookkeeping, not data: notes about filtered values, keyed like the
# event, and the installed packages (pytokens is a package, not a token).
UNSCRUBBED_SECTIONS = frozenset({"_meta", "modules"})


def scrub_event(event: dict[str, Any], hint: dict[str, Any]) -> dict[str, Any]:
    """
    before_send hook: the last filter before an event leaves the process.

    See docs/security.md#error-tracking for what it filters.
    """
    request = event.get("request")
    if isinstance(request, dict):
        headers = request.get("headers")
        if isinstance(headers, dict):
            for name in headers:
                if name.lower() in SENSITIVE_HEADERS:
                    headers[name] = FILTERED
        if "data" in request:
            request["data"] = _scrub_data(request["data"])
        request.pop("cookies", None)
    for section in event.keys() - UNSCRUBBED_SECTIONS:
        event[section] = _scrub_secrets(event[section])
    return event


def _scrub_secrets(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            name: FILTERED if _names_a_secret(name) else _scrub_secrets(item)
            for name, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_scrub_secrets(item) for item in value]
    if isinstance(value, str):
        return URL_CREDENTIALS.sub(rf"\1{FILTERED}@", value)
    return value


def scrub_span(span: dict[str, Any], hint: dict[str, Any]) -> dict[str, Any]:
    """
    before_send_span hook: the last filter before a span leaves the process.

    Tracing is optional (SENTRY_TRACES_SAMPLE_RATE). The SDK keeps only the name and
    the attributes of what this returns; a span cannot be dropped here.
    """
    if "name" in span:
        span["name"] = _scrub_secrets(span["name"])
    if "attributes" in span:
        span["attributes"] = _scrub_attributes(span["attributes"])
    return span


def _scrub_attributes(attributes: Any) -> Any:
    scrubbed = _scrub_secrets(attributes)
    if isinstance(scrubbed, dict):
        # An attribute is named like http.request.header.x-session-token: its last
        # part is the name that counts.
        for name in scrubbed:
            if (
                isinstance(name, str)
                and name.lower().rsplit(".", 1)[-1] in SENSITIVE_NAMES
            ):
                scrubbed[name] = FILTERED
    return scrubbed


def _names_a_secret(name: object) -> bool:
    if not isinstance(name, str):
        return False
    lowered = name.lower()
    return lowered in SENSITIVE_NAMES or any(
        part in lowered for part in SENSITIVE_NAME_PARTS
    )


def _scrub_data(data: Any) -> Any:
    if isinstance(data, dict):
        return {
            key: FILTERED
            if isinstance(key, str) and key.lower() in SENSITIVE_KEYS
            else _scrub_data(value)
            for key, value in data.items()
        }
    if isinstance(data, list):
        return [_scrub_data(item) for item in data]
    return data


def init_sentry(
    *,
    dsn: str,
    environment: str,
    release: str | None,
    traces_sample_rate: float,
) -> None:
    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        release=release,
        traces_sample_rate=traces_sample_rate,
        integrations=[
            # cache_spans is on by default. A cache span carries the key, and the
            # cache key of a session contains the session token.
            DjangoIntegration(cache_spans=False),
            # level is the lowest severity sent as a Sentry log, a channel that
            # scrub_event does not see: off. Log records become breadcrumbs from
            # INFO, and events from ERROR.
            LoggingIntegration(
                level=None,
                breadcrumb_level=logging.INFO,
                event_level=logging.ERROR,
            ),
            # Explicit, so the worker reports the same way whatever sentry-sdk
            # detects by itself. No beat monitors: beat is an optional profile.
            CeleryIntegration(monitor_beat_tasks=False),
        ],
        # sentry-sdk turns this on by itself once redis-py is installed, and it
        # reports every cache key even with PII off: a session key is the
        # X-Session-Token credential. See docs/security.md#valkey-access.
        disabled_integrations=[RedisIntegration()],
        # PII off. Every category is spelled out: the defaults collect user
        # identity, cookies, request and response bodies and task arguments.
        data_collection={
            "user_info": False,
            "cookies": {"mode": "off"},
            "http_headers": {
                "request": {"mode": "denylist", "terms": CLIENT_ADDRESS_TERMS},
            },
            # The request body, scrubbed by scrub_event. Never the bodies of the
            # requests and responses the app makes.
            "http_bodies": ["incoming_request"],
            "url_query_params": {"mode": "denylist", "terms": CLIENT_ADDRESS_TERMS},
            "graphql": {"document": False, "variables": False},
            "gen_ai": {"inputs": False, "outputs": False},
            "mcp": {"inputs": False, "outputs": False},
            "database_query_data": False,
            # The arguments of every task: never. The event keeps the task name.
            "queues": False,
            # Local variables named like a credential are filtered by the SDK;
            # scrub_event filters the rest by name and masks URL credentials.
            "stack_frame_variables": {"mode": "denylist"},
        },
        before_send=scrub_event,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
        before_send_span=scrub_span,  # type: ignore[arg-type]  # pyright: ignore[reportArgumentType]
    )
