from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING
from typing import Any
from typing import cast
from urllib.parse import parse_qsl
from urllib.parse import urlencode

import pytest
import sentry_sdk
from hypothesis import given
from hypothesis import settings
from hypothesis import strategies as st
from sentry_sdk.integrations.celery import CeleryIntegration
from sentry_sdk.integrations.django import DjangoIntegration
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.integrations.redis import RedisIntegration

from core import sentry
from core.logging import REQUEST_ID_HEADER
from core.sentry import FILTERED
from core.sentry import scrub_event
from core.sentry import scrub_span
from core.tests.guard_values import FAKE_DSN
from core.tests.production_settings import run_python

if TYPE_CHECKING:
    from hypothesis.strategies import DrawFn
    from sentry_sdk.types import Event
    from sentry_sdk.types import SpanJSON

# Throwaway values that must never reach Sentry.
URL_SECRET = "tests-only-url-secret"  # noqa: S105
TOKEN_SECRET = "tests-only-token-secret"  # noqa: S105
DB_SECRET = "tests-only-db-secret"  # noqa: S105
HOOK_SECRET = "tests-only-hook-secret"  # noqa: S105
SECRETS = (URL_SECRET, TOKEN_SECRET, DB_SECRET, HOOK_SECRET)
BROKER_HOST = "valkey.tests.invalid:6379"
BROKER_URL = f"redis://:{URL_SECRET}@{BROKER_HOST}/1"
MASKED_BROKER_URL = f"redis://{FILTERED}@{BROKER_HOST}/1"
CALLBACK_URL = f"https://hooks:{HOOK_SECRET}@hooks.tests.invalid/done"
MASKED_CALLBACK_URL = f"https://{FILTERED}@hooks.tests.invalid/done"
# The id of the request that enqueued the failing task below.
REQUEST_ID = "tests-request-7"
IS_INITIALIZED = (
    "import config.settings.production, sentry_sdk\n"
    "print(sentry_sdk.is_initialized())\n"
)
REDIS_INTEGRATION_IS_ACTIVE = (
    "import config.settings.production, sentry_sdk\n"
    "from sentry_sdk.integrations.redis import RedisIntegration\n"
    "print(sentry_sdk.get_client().get_integration(RedisIntegration) is not None)\n"
)
# A worker with Sentry on, as production configures it, whose task fails while it
# holds secrets. A request enqueued it, so its message carries the request id.
# The events go to a transport that keeps them instead of sending.
FAILED_TASK_EVENTS = (
    "import json\n"
    "import sentry_sdk\n"
    "from sentry_sdk.transport import Transport\n"
    "\n"
    "class Capture(Transport):\n"
    "    def __init__(self):\n"
    "        super().__init__()\n"
    "        self.events = []\n"
    "        self.item_types = []\n"
    "    def capture_envelope(self, envelope):\n"
    "        self.item_types += [item.type for item in envelope.items]\n"
    "        event = envelope.get_event()\n"
    "        if event is not None:\n"
    "            self.events.append(event)\n"
    "\n"
    "capture = Capture()\n"
    "real_init = sentry_sdk.init\n"
    "sentry_sdk.init = lambda **options: real_init(transport=capture, **options)\n"
    "import config.settings.production\n"
    "import django\n"
    "django.setup()\n"
    "import logging\n"
    "from celery import shared_task\n"
    "\n"
    "@shared_task(name='core.tests.failing_report')\n"
    "def failing_report(*, report_id, callback_url):\n"
    "    retries = 3\n"
    f"    api_token = '{TOKEN_SECRET}'\n"
    f"    db_password = '{DB_SECRET}'\n"
    f"    broker_url = '{BROKER_URL}'\n"
    "    logging.getLogger('core.tests').info('calling %s', callback_url)\n"
    "    raise RuntimeError('cannot reach ' + broker_url)\n"
    "\n"
    "failing_report.apply(\n"
    f"    kwargs=dict(report_id=7, callback_url='{CALLBACK_URL}'),\n"
    f"    headers={{{REQUEST_ID_HEADER!r}: {REQUEST_ID!r}}},\n"
    ")\n"
    "sentry_sdk.flush()\n"
    "print(json.dumps(dict(events=capture.events, types=capture.item_types)))\n"
)


def _scrubbed(event: object) -> Any:
    """scrub_event on a plain value, as the hook receives sentry-sdk's JSON."""
    return scrub_event(cast("Event", event), {})


def _scrubbed_span(span: object) -> Any:
    """scrub_span on a plain value, as the hook receives sentry-sdk's JSON."""
    return scrub_span(cast("SpanJSON", span), {})


def _event() -> dict[str, Any]:
    return {
        "request": {
            "headers": {
                "x-session-token": "session-secret",
                "X-Email-Verification-Key": "verify-secret",
                "Accept": "application/json",
            },
            "data": {
                "password": "hunter-two",
                "name": "Ada",
                "steps": [{"code": "123456", "label": "verify"}],
            },
            "cookies": {"sessionid": "cookie-secret"},
        },
    }


def test_scrub_event_filters_credential_headers_in_any_casing() -> None:
    headers = _scrubbed(_event())["request"]["headers"]

    assert headers["x-session-token"] == FILTERED
    assert headers["X-Email-Verification-Key"] == FILTERED
    assert headers["Accept"] == "application/json"


def test_scrub_event_filters_sensitive_body_fields_recursively() -> None:
    data = _scrubbed(_event())["request"]["data"]

    assert data["password"] == FILTERED
    assert data["steps"][0]["code"] == FILTERED
    assert data["name"] == "Ada"
    assert data["steps"][0]["label"] == "verify"


def test_scrub_event_drops_cookies_and_tolerates_events_without_them() -> None:
    assert "cookies" not in _scrubbed(_event())["request"]
    assert _scrubbed({"message": "boom"}) == {"message": "boom"}
    without_cookies = {"request": {"headers": {"Accept": "application/json"}}}
    assert _scrubbed(without_cookies) == {
        "request": {"headers": {"Accept": "application/json"}},
    }


def test_scrub_event_filters_headers_and_query_strings_given_as_pairs() -> None:
    # The protocol's ordered maps: [name, value] pairs, as lists or as tuples.
    request = _scrubbed(
        {
            "request": {
                "headers": [
                    ["X-Session-Token", "session-secret"],
                    ("authorization", "Bearer token-secret"),
                    ["X-Api-Token", "api-secret"],
                    ["Accept", "application/json"],
                ],
                "query_string": [["token", "query-secret"], ["page", "2"]],
            },
        }
    )["request"]

    assert request["headers"] == [
        ["X-Session-Token", FILTERED],
        ["authorization", FILTERED],
        ["X-Api-Token", FILTERED],
        ["Accept", "application/json"],
    ]
    assert request["query_string"] == [["token", FILTERED], ["page", "2"]]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (
            '{"password": "hunter-two", "name": "Ada"}',
            {"password": FILTERED, "name": "Ada"},
        ),
        (
            '[{"token": "token-secret"}, {"q": "tea"}]',
            [{"token": FILTERED}, {"q": "tea"}],
        ),
    ],
)
def test_scrub_event_filters_a_raw_json_body(raw: str, expected: object) -> None:
    assert (
        json.loads(_scrubbed({"request": {"data": raw}})["request"]["data"]) == expected
    )


def test_scrub_event_filters_a_raw_form_body_and_query_string() -> None:
    request = _scrubbed(
        {
            "request": {
                "data": "password=hunter-two&u=ada",
                "query_string": "token=query-secret&page=2",
            },
        }
    )["request"]

    assert parse_qsl(request["data"]) == [("password", FILTERED), ("u", "ada")]
    assert parse_qsl(request["query_string"]) == [("token", FILTERED), ("page", "2")]


def test_scrub_event_keeps_blank_form_fields_and_brackets_as_written() -> None:
    request = _scrubbed({"request": {"data": "a=&password=hunter-two"}})["request"]

    assert request["data"] == "a=&password=[Filtered]"


@pytest.mark.parametrize("raw", ["hunter-two", "a=b&c"])
def test_scrub_event_filters_a_raw_body_it_cannot_read(raw: str) -> None:
    # Neither JSON nor a form: nothing shows that it holds no secret.
    assert _scrubbed({"request": {"data": raw}})["request"]["data"] == FILTERED


@pytest.mark.parametrize("raw", ['{"name":"Ada"}', "[1,2]", "page=2&q=tea%20time", ""])
def test_scrub_event_keeps_a_raw_body_without_secrets_as_it_came(raw: str) -> None:
    # Byte for byte: json.dumps and urlencode would write these differently.
    request = _scrubbed({"request": {"data": raw, "query_string": raw}})["request"]

    assert request["data"] == raw
    assert request["query_string"] == raw


def _task_event() -> dict[str, Any]:
    """An error event shaped like the one a failed Celery task sends."""
    return {
        "level": "error",
        "logentry": {"message": "retrying %s", "params": [BROKER_URL]},
        "exception": {
            "values": [
                {
                    "type": "RuntimeError",
                    "value": f"cannot reach {BROKER_URL}",
                    "mechanism": {"type": "celery", "handled": False},
                    "stacktrace": {
                        "frames": [
                            {
                                "function": "generate",
                                "context_line": f'    url = "{BROKER_URL}"',
                                "vars": {
                                    "broker_url": repr(BROKER_URL),
                                    "api_token": repr(TOKEN_SECRET),
                                    "DB_PASSWORD": repr(DB_SECRET),
                                    "retries": "3",
                                    "options": {
                                        "clientSecret": repr(TOKEN_SECRET),
                                        "timeout": "5",
                                    },
                                    "attempts": [
                                        {"refresh_token": repr(TOKEN_SECRET)},
                                        "'first'",
                                    ],
                                },
                            },
                        ],
                    },
                },
            ],
        },
        "extra": {
            "celery-job": {
                "task_name": "reports.generate",
                "args": FILTERED,
                "kwargs": FILTERED,
            },
            "sys.argv": ["celery", "--broker", BROKER_URL],
        },
        "breadcrumbs": {
            "values": [{"message": f"connecting to {BROKER_URL}", "data": {}}],
        },
    }


def _task_frame(event: dict[str, Any]) -> dict[str, Any]:
    return event["exception"]["values"][0]["stacktrace"]["frames"][0]


def test_scrub_event_masks_url_credentials_in_every_part_of_a_task_event() -> None:
    event = _scrubbed(_task_event())

    frame = _task_frame(event)
    assert frame["vars"]["broker_url"] == repr(MASKED_BROKER_URL)
    assert frame["context_line"] == f'    url = "{MASKED_BROKER_URL}"'
    assert event["exception"]["values"][0]["value"] == (
        f"cannot reach {MASKED_BROKER_URL}"
    )
    assert event["logentry"]["params"] == [MASKED_BROKER_URL]
    assert event["extra"]["sys.argv"] == ["celery", "--broker", MASKED_BROKER_URL]
    assert event["breadcrumbs"]["values"][0]["message"] == (
        f"connecting to {MASKED_BROKER_URL}"
    )


def test_scrub_event_filters_secret_named_variables_and_keeps_the_others() -> None:
    event = _scrubbed(_task_event())

    variables = _task_frame(event)["vars"]
    assert variables["api_token"] == FILTERED
    assert variables["DB_PASSWORD"] == FILTERED
    assert variables["options"] == {"clientSecret": FILTERED, "timeout": "5"}
    assert variables["attempts"] == [{"refresh_token": FILTERED}, "'first'"]
    # What is left is still useful to debug the failure.
    assert variables["retries"] == "3"
    assert event["extra"]["celery-job"]["task_name"] == "reports.generate"
    assert event["exception"]["values"][0]["mechanism"]["type"] == "celery"


def test_a_scrubbed_task_event_holds_no_secret_anywhere() -> None:
    raw = json.dumps(_task_event())
    assert all(secret in raw for secret in (URL_SECRET, TOKEN_SECRET, DB_SECRET))

    sent = json.dumps(_scrubbed(_task_event()))

    assert [secret for secret in SECRETS if secret in sent] == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # A password that contains "@": everything up to the last one goes.
        (
            f"postgres://app:p@ss-{DB_SECRET}@db.tests.invalid:5432/app",
            f"postgres://{FILTERED}@db.tests.invalid:5432/app",
        ),
        # The scheme in any case.
        (
            f"REDIS://:{URL_SECRET}@{BROKER_HOST}/1",
            f"REDIS://{FILTERED}@{BROKER_HOST}/1",
        ),
        # Every URL of a text.
        (
            f"primary {BROKER_URL}, replica redis://:{URL_SECRET}@replica.tests.invalid/0",
            f"primary {MASKED_BROKER_URL}, replica redis://{FILTERED}@replica.tests.invalid/0",
        ),
    ],
)
def test_scrub_event_masks_the_credentials_of_a_url(text: str, expected: str) -> None:
    assert _scrubbed({"message": text}) == {"message": expected}


@pytest.mark.parametrize(
    "text",
    [
        # An "@" after the host is not a credential: in the path, the query or
        # the fragment, each right after the host.
        "https://app.tests.invalid/users/ada@tests.invalid",
        "https://app.tests.invalid?q=ada@tests.invalid",
        "https://app.tests.invalid#ada@tests.invalid",
        # Nor is one past the end of the URL, or in prose.
        "https://app.tests.invalid by ada@tests.invalid",
        "ada@tests.invalid wrote to bob@tests.invalid",
    ],
)
def test_scrub_event_keeps_text_without_url_credentials(text: str) -> None:
    assert _scrubbed({"message": text}) == {"message": text}


# The names docs/security.md#error-tracking promises to filter: names that
# contain a secret word, credentials and client addresses matched whole, and
# our own header and body field. A literal list, not core.sentry's sets, so a
# name dropped from them fails here.
SECRET_NAMES = (
    *("api_token", "DB_PASSWORD", "clientSecret", "refresh_token", "password_hash"),
    *("X-Upload-Token", "api_key", "X-Api-Key", "credentials", "private_key"),
    *("sessionid", "Proxy-Authorization", "X_Forwarded_For", "remote_addr"),
    *("ip_address", "x-session-token", "code"),
)
# Names a secret can sit under, and the sections of an event it can be in. The
# section itself is never matched by name (its names are the protocol's), and
# _meta and modules are Sentry's bookkeeping, not data.
NESTING = ("extra", "data", "steps", "options", "vars", "values")
SECTIONS = ("extra", "user", "contexts", "breadcrumbs", "exception", "request", "tags")
LEAK = "tests-only-leak"


def _in_any_case(name: str) -> st.SearchStrategy[str]:
    return st.lists(st.booleans(), min_size=len(name), max_size=len(name)).map(
        lambda upper: "".join(
            char.upper() if up else char.lower()
            for char, up in zip(name, upper, strict=True)
        )
    )


@st.composite
def _events_with_a_secret(draw: DrawFn) -> dict[str, object]:
    name = draw(st.sampled_from(SECRET_NAMES).flatmap(_in_any_case))
    held = draw(st.sampled_from([LEAK, [LEAK], {"inner": LEAK}]))
    # The protocol's two shapes of a map: a dict and a list of [name, value].
    holder: object = draw(
        st.sampled_from([{name: held, "retries": 3}, [[name, held], ["retries", 3]]])
    )
    for step in draw(st.lists(st.sampled_from([*NESTING, None]), max_size=4)):
        holder = [holder] if step is None else {step: holder}
    section = draw(st.sampled_from(SECTIONS))
    if section == "request" and draw(st.booleans()):
        # The third shape, for a request's headers, query string and body: a
        # raw JSON or form string.
        field = draw(st.sampled_from(["headers", "query_string", "data"]))
        raw = draw(st.sampled_from([json.dumps(holder), urlencode([(name, LEAK)])]))
        return {"request": {field: raw}}
    return {section: holder}


# Every run checks the same events, until Hypothesis is upgraded.
@settings(max_examples=500, deadline=None, derandomize=True, database=None)
@given(_events_with_a_secret())
def test_no_value_under_a_secret_name_reaches_sentry(event: dict[str, object]) -> None:
    assert LEAK not in json.dumps(_scrubbed(event)), event


def test_scrub_event_keeps_harmless_names_and_values_that_are_not_text() -> None:
    extra = {
        "retries": 3,
        "report_id": "7",
        "broker_host": BROKER_HOST,
        # Close to a secret word, but not one.
        "tokyo": "office",
        "pass_count": 2,
        "enabled": True,
        "nothing": None,
        "ratio": 0.5,
        "pair": ("a", 1),
    }

    scrubbed = _scrubbed({"extra": dict(extra)})["extra"]

    assert scrubbed == {**extra, "pair": ["a", 1]}


def test_scrub_event_leaves_the_notes_and_package_list_of_sentry_alone() -> None:
    # _meta mirrors the event to say what was filtered: its "password" entry is a
    # note about a variable, not a value. modules lists the installed packages.
    meta = {"extra": {"password": {"": {"rem": [["!config", "s"]]}}}}
    modules = {"pytokens": "0.3.0", "django": "6.1.3"}

    event = _scrubbed({"_meta": meta, "modules": modules, "extra": {}})

    assert event["_meta"] == {"extra": {"password": {"": {"rem": [["!config", "s"]]}}}}
    assert event["modules"] == {"pytokens": "0.3.0", "django": "6.1.3"}


def test_scrub_event_filters_a_section_sentry_sdk_does_not_type_yet() -> None:
    event = _scrubbed({"future_section": {"password": "x", "url": BROKER_URL}})

    assert event == {"future_section": {"password": FILTERED, "url": MASKED_BROKER_URL}}


@pytest.mark.parametrize("value", [None, "boom", ["a", "list"]])
def test_the_hooks_return_a_value_that_is_not_a_mapping_as_it_came(
    value: object,
) -> None:
    # sentry-sdk always passes a dict; anything else goes back untouched, and
    # the hook never raises inside the SDK.
    assert _scrubbed(value) is value
    assert _scrubbed_span(value) is value


def test_init_sentry_passes_its_arguments_and_scrubs_every_event(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Any] = {}
    monkeypatch.setattr(sentry_sdk, "init", lambda **kw: captured.update(kw))
    logging_kwargs: dict[str, Any] = {}

    def logging_integration(**kwargs: Any) -> LoggingIntegration:
        logging_kwargs.update(kwargs)
        return LoggingIntegration(**kwargs)

    monkeypatch.setattr(sentry, "LoggingIntegration", logging_integration)

    sentry.init_sentry(
        dsn=FAKE_DSN,
        environment="tests",
        release="abc123",
        traces_sample_rate=0.0,
    )

    assert captured["dsn"] == FAKE_DSN
    assert captured["environment"] == "tests"
    assert captured["release"] == "abc123"
    assert captured["traces_sample_rate"] == 0.0
    assert captured["before_send"] is scrub_event
    assert captured["before_send_span"] is scrub_span
    # Log records become breadcrumbs from INFO, and events from ERROR. They are
    # not sent as Sentry logs, a channel that scrub_event does not see.
    assert logging_kwargs == {
        "level": None,
        "breadcrumb_level": logging.INFO,
        "event_level": logging.ERROR,
    }
    # Options the SDK no longer has: init would refuse them.
    assert not {"send_default_pii", "event_scrubber", "before_send_transaction"} & (
        captured.keys()
    )


def _init_kwargs(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    captured: dict[str, Any] = {}
    monkeypatch.setattr(sentry_sdk, "init", lambda **kw: captured.update(kw))
    sentry.init_sentry(
        dsn=FAKE_DSN,
        environment="tests",
        release=None,
        traces_sample_rate=0.0,
    )
    return captured


def test_init_sentry_disables_the_redis_integration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    disabled = _init_kwargs(monkeypatch)["disabled_integrations"]

    assert [type(integration) for integration in disabled] == [RedisIntegration]


def test_init_sentry_declares_the_celery_integration_without_beat_monitors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    integrations = _init_kwargs(monkeypatch)["integrations"]

    celery = [item for item in integrations if isinstance(item, CeleryIntegration)]
    assert len(celery) == 1
    assert celery[0].monitor_beat_tasks is False


def test_init_sentry_keeps_pii_and_task_arguments_out_of_what_the_sdk_collects(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    collected = _init_kwargs(monkeypatch)["data_collection"]

    # Every category, so a default of sentry-sdk never decides one. A missing
    # "terms" falls back to the SDK's own denylist, without the client address.
    client_address = ["forwarded", "-ip", "remote-", "via", "-user"]
    assert collected == {
        "user_info": False,
        "cookies": {"mode": "off"},
        "http_headers": {"request": {"mode": "denylist", "terms": client_address}},
        # The body of a request is scrubbed by scrub_event. Never the body of
        # what the app sends or receives, or the arguments of a task.
        "http_bodies": ["incoming_request"],
        "url_query_params": {"mode": "denylist", "terms": client_address},
        "graphql": {"document": False, "variables": False},
        "gen_ai": {"inputs": False, "outputs": False},
        "mcp": {"inputs": False, "outputs": False},
        "database_query_data": False,
        "queues": False,
        "stack_frame_variables": {"mode": "denylist"},
    }


def test_init_sentry_keeps_log_records_out_of_sentry_logs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    integrations = _init_kwargs(monkeypatch)["integrations"]

    [logging_integration] = [
        item for item in integrations if isinstance(item, LoggingIntegration)
    ]
    assert logging_integration._logs_handler is None  # noqa: SLF001
    assert logging_integration._event_handler is not None  # noqa: SLF001
    assert logging_integration._breadcrumb_handler is not None  # noqa: SLF001


def test_init_sentry_turns_the_django_cache_spans_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    integrations = _init_kwargs(monkeypatch)["integrations"]

    [django] = [item for item in integrations if isinstance(item, DjangoIntegration)]
    # A cache span carries the cache key, and a session's key has its token.
    assert django.cache_spans is False


def _span() -> dict[str, Any]:
    """A span as before_send_span receives it."""
    return {
        "name": f"GET {CALLBACK_URL}",
        "status": "ok",
        "attributes": {
            "http.request.header.x-session-token": "session-secret",
            "http.request.header.x-email-verification-key": "verify-secret",
            "http.request.header.accept": "application/json",
            "url.full": CALLBACK_URL,
            "db.password": DB_SECRET,
            "http.response.status_code": 200,
            "sentry.op": "http.server",
        },
    }


def test_scrub_span_filters_credentials_in_the_name_and_attributes() -> None:
    span = _scrubbed_span(_span())

    assert span["name"] == f"GET {MASKED_CALLBACK_URL}"
    assert span["attributes"] == {
        "http.request.header.x-session-token": FILTERED,
        "http.request.header.x-email-verification-key": FILTERED,
        "http.request.header.accept": "application/json",
        "url.full": MASKED_CALLBACK_URL,
        "db.password": FILTERED,
        "http.response.status_code": 200,
        "sentry.op": "http.server",
    }
    assert [secret for secret in SECRETS if secret in json.dumps(span)] == []


def test_scrub_span_reads_an_attribute_name_without_a_dot_whole() -> None:
    span = _scrubbed_span(
        {"attributes": {"x-session-token": "abc", "accept": "application/json"}}
    )

    assert span["attributes"] == {
        "x-session-token": FILTERED,
        "accept": "application/json",
    }


def test_scrub_span_tolerates_a_span_without_name_or_attributes() -> None:
    assert _scrubbed_span({"status": "ok"}) == {"status": "ok"}
    assert _scrubbed_span({"name": "GET /health/", "attributes": None}) == {
        "name": "GET /health/",
        "attributes": None,
    }


@pytest.fixture(scope="module")
def failed_task_run() -> dict[str, Any]:
    """What reaches the transport for the failed task of FAILED_TASK_EVENTS."""
    result = run_python(FAILED_TASK_EVENTS, env={"SENTRY_DSN": FAKE_DSN})
    return json.loads(result.stdout.splitlines()[-1])


@pytest.fixture
def failed_task_event(failed_task_run: dict[str, Any]) -> dict[str, Any]:
    """The one event Sentry sends for that task."""
    [event] = failed_task_run["events"]
    return event


def test_a_failed_task_sends_no_secret_to_sentry(
    failed_task_event: dict[str, Any],
) -> None:
    event = failed_task_event
    [exception] = event["exception"]["values"]
    frame = exception["stacktrace"]["frames"][-1]
    variables = frame["vars"]
    assert exception["mechanism"]["type"] == "celery"
    assert frame["function"] == "failing_report"
    assert variables["retries"] == "3"
    assert variables["report_id"] == "7"
    # The event names the task. Its arguments, which hold the callback URL with
    # its password, are not collected at all.
    assert event["extra"]["celery-job"] == {"task_name": "core.tests.failing_report"}
    # Secrets by name, and credentials inside URLs whatever their name.
    assert variables["api_token"] == FILTERED
    assert variables["db_password"] == FILTERED
    assert variables["broker_url"] == repr(MASKED_BROKER_URL)
    assert variables["callback_url"] == repr(MASKED_CALLBACK_URL)
    assert exception["value"] == f"cannot reach {MASKED_BROKER_URL}"
    sent = json.dumps(event)
    assert [secret for secret in SECRETS if secret in sent] == []


def test_a_failed_task_reports_the_request_id_of_its_caller(
    failed_task_event: dict[str, Any],
) -> None:
    # The tag a request's own events carry: the event matches the log lines of
    # the request and of the task (docs/security.md#error-tracking).
    assert failed_task_event["tags"]["request_id"] == REQUEST_ID


def test_log_records_reach_sentry_only_as_scrubbed_breadcrumbs(
    failed_task_run: dict[str, Any],
    failed_task_event: dict[str, Any],
) -> None:
    # LoggingIntegration(level=...) sends records as Sentry logs, which scrub_event
    # never sees: the task logged a line with the callback URL before it failed,
    # and only the event holds it, as a breadcrumb.
    assert failed_task_run["types"] == ["event"]
    [breadcrumb] = [
        crumb
        for crumb in failed_task_event["breadcrumbs"]["values"]
        if crumb.get("category") == "core.tests"
    ]
    assert breadcrumb["message"] == f"calling {MASKED_CALLBACK_URL}"


def test_production_keeps_the_redis_integration_off() -> None:
    # sentry-sdk enables it by itself as soon as redis-py is installed.
    result = run_python(REDIS_INTEGRATION_IS_ACTIVE, env={"SENTRY_DSN": FAKE_DSN})

    assert result.stdout.strip() == "False"


def test_production_starts_without_sentry_when_dsn_is_empty() -> None:
    assert run_python(IS_INITIALIZED).stdout.strip() == "False"


def test_production_enables_sentry_when_dsn_is_set() -> None:
    result = run_python(IS_INITIALIZED, env={"SENTRY_DSN": FAKE_DSN})

    assert result.stdout.strip() == "True"
