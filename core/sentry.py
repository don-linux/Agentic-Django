"""
Optional Sentry error reporting, with PII off and credentials scrubbed.

What the SDK collects is set by data_collection; scrub_event (before_send) and
scrub_span (before_send_span) are the last filter before anything leaves the
process. See docs/security.md#error-tracking.
"""

from __future__ import annotations

import json
import logging
import re
from typing import TYPE_CHECKING
from typing import TypeIs
from urllib.parse import parse_qsl
from urllib.parse import urlencode

import sentry_sdk
from sentry_sdk.integrations.celery import CeleryIntegration
from sentry_sdk.integrations.django import DjangoIntegration
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.integrations.redis import RedisIntegration

if TYPE_CHECKING:
    from sentry_sdk.types import Hint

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
# The query string in the text form of a Django request, "<WSGIRequest: GET
# '/path/?a=b'>" (HttpRequest.__repr__ quotes get_full_path()), as a local
# variable holding the request is sent. data_collection filters the request's
# own query string, not this copy. It ends at the closing quote, or at the end
# of a value the SDK cut short.
REQUEST_QUERY = re.compile(
    r"(<\w*Request: [A-Z]+ (['\"])(?:(?!\2)[^?])*\?).*?(?=\2>|\Z)", re.DOTALL
)
# Sentry's own bookkeeping, not data: notes about filtered values, keyed like the
# event, and the installed packages (pytokens is a package, not a token).
UNSCRUBBED_SECTIONS = frozenset({"_meta", "modules"})
# The request fields that the protocol lets an SDK send as a raw string as well as
# a dict or a list of [name, value] pairs. Cookies are dropped whole.
RAW_REQUEST_MAPS = ("headers", "query_string", "data")


def scrub_event[E](event: E, _hint: Hint) -> E:
    """
    before_send hook: the last filter before an event leaves the process.

    Every section is walked by name, the ones sentry-sdk's Event type does not
    list yet included. See docs/security.md#error-tracking for what it filters.
    It takes the serialized JSON sentry-sdk hands it, of whatever shape, and
    returns that same object, filtered in place: a value that is not a dict
    comes back untouched. sentry_sdk.init checks it as before_send with E as
    sentry-sdk's Event.
    """
    sections = _as_dict(event)
    if sections is None:
        return event
    request = _as_dict(sections.get("request"))
    if request is not None:
        request.pop("cookies", None)
        for field in RAW_REQUEST_MAPS:
            raw = request.get(field)
            if isinstance(raw, str):
                request[field] = _scrub_raw(raw)
    for section in sections.keys() - UNSCRUBBED_SECTIONS:
        sections[section] = _scrub_secrets(sections[section])
    return event


def _is_dict(value: object) -> TypeIs[dict[object, object]]:
    return isinstance(value, dict)


def _is_sequence(value: object) -> TypeIs[list[object] | tuple[object, ...]]:
    return isinstance(value, list | tuple)


def _as_dict(value: object) -> dict[object, object] | None:
    # The keys are strings in practice: sentry-sdk serializes an event before
    # before_send (sentry_sdk/client.py, _prepare_event), and builds a span's
    # JSON from its string-keyed attributes (sentry_sdk/traces.py,
    # Span._to_json). Only a string key is matched against the secret names.
    return value if _is_dict(value) else None


def _as_items(value: object) -> list[object] | None:
    return list(value) if _is_sequence(value) else None


def _as_pairs(items: list[object]) -> list[tuple[str, object]] | None:
    # A map given as [name, value] pairs: the protocol's "list of tuples", which
    # keeps the order and repeated names of headers, cookies and query strings.
    pairs: list[tuple[str, object]] = []
    for item in items:
        match _as_items(item):
            case [str() as name, value]:
                pairs.append((name, value))
            case _:
                return None
    return pairs


def _scrub_secrets(value: object) -> object:
    """Filter every value under a secret name, in a dict or in [name, value] pairs."""
    mapping = _as_dict(value)
    if mapping is not None:
        return {name: _scrub_named(name, item) for name, item in mapping.items()}
    items = _as_items(value)
    if items is not None:
        pairs = _as_pairs(items)
        if pairs is not None:
            return [[name, _scrub_named(name, item)] for name, item in pairs]
        return [_scrub_secrets(item) for item in items]
    if isinstance(value, str):
        return _scrub_text(value)
    return value


def _scrub_named(name: object, value: object) -> object:
    return FILTERED if _names_a_secret(name) else _scrub_secrets(value)


def _scrub_text(text: str) -> str:
    text = REQUEST_QUERY.sub(rf"\1{FILTERED}", text)
    return URL_CREDENTIALS.sub(rf"\1{FILTERED}@", text)


def _scrub_raw(text: str) -> str:
    """
    A request map sent as a raw string: a JSON object or list, a form, or opaque.

    JSON and a form are filtered by name and come back unchanged when nothing was
    filtered. Anything else may hold a secret that no name points at.
    """
    try:
        parsed: object = json.loads(text)
    except ValueError:
        parsed = None
    mapping = _as_dict(parsed)
    structure = mapping if mapping is not None else _as_items(parsed)
    if structure is not None:
        scrubbed = _scrub_secrets(structure)
        return text if scrubbed == structure else json.dumps(scrubbed)
    try:
        fields = parse_qsl(text, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        return FILTERED
    kept = [
        (name, FILTERED if _names_a_secret(name) else _scrub_text(value))
        for name, value in fields
    ]
    return text if kept == fields else urlencode(kept, safe="[]")


def scrub_span[S](span: S, _hint: Hint) -> S:
    """
    before_send_span hook: the last filter before a span leaves the process.

    Like scrub_event, it filters the object it is given in place and returns it;
    sentry_sdk.init checks it as before_send_span with S as sentry-sdk's SpanJSON.

    Tracing is optional (SENTRY_TRACES_SAMPLE_RATE). The SDK keeps only the name and
    the attributes of what this returns; a span cannot be dropped here.
    """
    fields = _as_dict(span)
    if fields is None:
        return span
    if "name" in fields:
        fields["name"] = _scrub_secrets(fields["name"])
    if "attributes" in fields:
        fields["attributes"] = _scrub_attributes(fields["attributes"])
    return span


def _scrub_attributes(attributes: object) -> object:
    scrubbed = _scrub_secrets(attributes)
    mapping = _as_dict(scrubbed)
    if mapping is not None:
        # An attribute is named like http.request.header.x-session-token: its last
        # part is the name that counts.
        for name in mapping:
            if (
                isinstance(name, str)
                and name.lower().rsplit(".", 1)[-1] in SENSITIVE_NAMES
            ):
                mapping[name] = FILTERED
    return scrubbed


def _names_a_secret(name: object) -> bool:
    if not isinstance(name, str):
        return False
    lowered = name.lower()
    return lowered in SENSITIVE_NAMES or any(
        part in lowered for part in SENSITIVE_NAME_PARTS
    )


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
        before_send=scrub_event,
        before_send_span=scrub_span,
    )
