"""
Optional Sentry error reporting, without credentials or personal data.

data_collection decides what the SDK collects; before_send filters what log calls
and exception messages add. See docs/security.md#error-tracking.
"""

from __future__ import annotations

import logging
import re
from typing import TYPE_CHECKING
from typing import cast

import sentry_sdk
from sentry_sdk.integrations.argv import ArgvIntegration
from sentry_sdk.integrations.celery import CeleryIntegration
from sentry_sdk.integrations.django import DjangoIntegration
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.integrations.redis import RedisIntegration

from core.middleware import NO_REQUEST_ID
from core.middleware import request_id_var

if TYPE_CHECKING:
    from sentry_sdk.types import Event
    from sentry_sdk.types import Hint

FILTERED = "[Filtered]"
# A request header is sent as it came if its name contains one of these; the SDK
# filters the value of every other one, so a new secret header needs nothing here.
SENT_HEADERS = ["content-length", "content-type", "user-agent", "x-request-id"]
# The parts of an event that log calls, exceptions and set_context() fill.
_FILTERED_SECTIONS = (
    "breadcrumbs",
    "contexts",
    "exception",
    "extra",
    "logentry",
    "message",
    "tags",
)
_SECRET_NAME = re.compile(
    r"passw|token|secret|credential|authorization|cookie|session_?(id|key)|"
    r"api[-_]?key|^(code|key|email)$",
    re.IGNORECASE,
)
# The credentials of a URL (redis://:<password>@host, https://<user>:<password>@host).
# They end at the last "@" before the path, so an email address in a path stays.
_URL_CREDENTIALS = re.compile(r"\b([a-z][a-z0-9+.-]*://)[^\s/?#]*@", re.IGNORECASE)


def before_send(event: Event, _hint: Hint) -> Event:
    """Tag the event with the request id, and filter secrets by name and in URLs."""
    request_id = request_id_var.get()
    if request_id != NO_REQUEST_ID:
        event.setdefault("tags", {})["request_id"] = request_id
    sections = cast("dict[str, object]", event)
    for section in _FILTERED_SECTIONS & sections.keys():
        sections[section] = _filtered(sections[section])
    return event


def _filtered(value: object) -> object:
    if isinstance(value, dict):
        return {
            name: FILTERED if _SECRET_NAME.search(str(name)) else _filtered(item)
            for name, item in value.items()
            # Django's log records carry the request, whose text has the query string.
            if name != "request"
        }
    if isinstance(value, list):
        return [_filtered(item) for item in value]
    if isinstance(value, str):
        return _URL_CREDENTIALS.sub(rf"\1{FILTERED}@", value)
    return value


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
        # Not traces_sample_rate: a caller's sentry-trace header would override it.
        traces_sampler=lambda _context: traces_sample_rate,
        # Nor does another company's server get the release and the environment.
        trace_propagation_targets=[],
        integrations=[
            # A cache span carries the key, which can hold an address or an IP.
            DjangoIntegration(cache_spans=False),
            # level is the lowest severity sent as a Sentry log, a channel that
            # before_send does not see: off. Log records become breadcrumbs from
            # INFO, and events from ERROR.
            LoggingIntegration(
                level=None,
                breadcrumb_level=logging.INFO,
                event_level=logging.ERROR,
            ),
            # No beat monitors: beat is an optional profile.
            CeleryIntegration(monitor_beat_tasks=False),
        ],
        # On by default. The first reports the arguments of a command, such as the
        # address given to anonymize_user, and the second every cache key.
        disabled_integrations=[ArgvIntegration(), RedisIntegration()],
        # Every category is spelled out: the defaults collect user identity,
        # cookies, request and response bodies and task arguments.
        data_collection={
            "user_info": False,
            "cookies": {"mode": "off"},
            "http_headers": {
                "request": {"mode": "allowlist", "terms": SENT_HEADERS},
            },
            "http_bodies": [],
            "url_query_params": {"mode": "off"},
            "graphql": {"document": False, "variables": False},
            "gen_ai": {"inputs": False, "outputs": False},
            "mcp": {"inputs": False, "outputs": False},
            "database_query_data": False,
            "queues": False,
            # User and EmailAddress print as the account's email.
            "stack_frame_variables": {"mode": "off"},
        },
        before_send=before_send,
    )
