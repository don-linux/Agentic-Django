from __future__ import annotations

import json
from typing import TYPE_CHECKING
from typing import Any
from urllib.parse import parse_qsl
from urllib.parse import urlencode

import pytest
from django.db import connection
from hypothesis import given
from hypothesis import settings
from hypothesis import strategies as st

from core.logging import REQUEST_ID_HEADER
from core.sentry import FILTERED
from core.sentry import scrub_event
from core.sentry import scrub_span
from core.tests.guard_values import FAKE_DSN
from core.tests.production_settings import run_python

if TYPE_CHECKING:
    from hypothesis.strategies import DrawFn

# Throwaway values that must never reach Sentry.
URL_SECRET = "tests-only-url-secret"
TOKEN_SECRET = "tests-only-token-secret"
DB_SECRET = "tests-only-db-secret"
HOOK_SECRET = "tests-only-hook-secret"
SECRETS = (URL_SECRET, TOKEN_SECRET, DB_SECRET, HOOK_SECRET)
# Under a name only sentry-sdk's own denylist filters, not scrub_event's.
JWT_SECRET = "tests-only-jwt-secret"
BROKER_HOST = "valkey.tests.invalid:6379"
BROKER_URL = f"redis://:{URL_SECRET}@{BROKER_HOST}/1"
MASKED_BROKER_URL = f"redis://{FILTERED}@{BROKER_HOST}/1"
CALLBACK_URL = f"https://hooks:{HOOK_SECRET}@hooks.tests.invalid/done"
MASKED_CALLBACK_URL = f"https://{FILTERED}@hooks.tests.invalid/done"
SENTRY_ENVIRONMENT = "tests"
RELEASE = "abc123"
# The id of the request that enqueued the failing task below.
REQUEST_ID = "tests-request-7"
IS_INITIALIZED = (
    "import config.settings.production, sentry_sdk\n"
    "print(sentry_sdk.is_initialized())\n"
)
# Production without SENTRY_DSN answers a request: the request id middleware
# tags Sentry events only when sentry_sdk is loaded and on.
REQUEST_WITHOUT_SENTRY = (
    "import json, sys\n"
    "import config.settings.production\n"
    "import django\n"
    "django.setup()\n"
    "from wsgiref.util import setup_testing_defaults\n"
    "from django.core.wsgi import get_wsgi_application\n"
    "environ = {'PATH_INFO': '/api/v1/missing/', 'HTTP_HOST': 'api.tests.invalid',\n"
    "           'HTTP_X_FORWARDED_PROTO': 'https', 'wsgi.url_scheme': 'https',\n"
    "           'HTTP_ACCEPT': 'application/json'}\n"
    "setup_testing_defaults(environ)\n"
    "statuses = []\n"
    "get_wsgi_application()(environ, lambda status, headers: statuses.append(status))\n"
    "print(json.dumps(dict(statuses=statuses, loaded='sentry_sdk' in sys.modules)))\n"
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
    f"    jwt = '{JWT_SECRET}'\n"
    f"    broker_url = '{BROKER_URL}'\n"
    "    logging.getLogger('core.tests').info('calling %s', callback_url)\n"
    "    logging.getLogger('core.tests').error('report %s failed', report_id)\n"
    "    raise RuntimeError('cannot reach ' + broker_url)\n"
    "\n"
    "failing_report.apply(\n"
    f"    kwargs=dict(report_id=7, callback_url='{CALLBACK_URL}'),\n"
    f"    headers={{{REQUEST_ID_HEADER!r}: {REQUEST_ID!r}}},\n"
    ")\n"
    "sentry_sdk.flush()\n"
    "print(json.dumps(dict(events=capture.events, types=capture.item_types)))\n"
)

# Production with tracing on: sentry-sdk 3 streams spans, each through
# before_send_span. One span holds a secret in its name and in an attribute.
TRACED_SPAN = (
    "import json\n"
    "import sentry_sdk\n"
    "from sentry_sdk.transport import Transport\n"
    "\n"
    "class Capture(Transport):\n"
    "    def __init__(self):\n"
    "        super().__init__()\n"
    "        self.spans = []\n"
    "    def capture_envelope(self, envelope):\n"
    "        for item in envelope.items:\n"
    "            if item.type == 'span':\n"
    "                self.spans += item.payload.json['items']\n"
    "\n"
    "capture = Capture()\n"
    "real_init = sentry_sdk.init\n"
    "sentry_sdk.init = lambda **options: real_init(transport=capture, **options)\n"
    "import config.settings.production\n"
    f"with sentry_sdk.start_span(name='GET {CALLBACK_URL}') as span:\n"
    f"    span.set_attribute('db.password', '{DB_SECRET}')\n"
    "sentry_sdk.flush()\n"
    "print(json.dumps(capture.spans))\n"
)

# Production with Sentry on: a request from a signed-in user, sent through a
# proxy, fails in its view. The client's address and identity ride in the
# headers, the query string and request.user; a password rides in the body.
CLIENT_ADDRESS = "203.0.113.9"
CLIENT_EMAIL = "ada@tests.invalid"
CLIENT_HEADERS = {
    "Forwarded": f"for={CLIENT_ADDRESS}",
    "X-Client-Ip": CLIENT_ADDRESS,
    "X-Remote-User": CLIENT_EMAIL,
    "Via": f"1.1 {CLIENT_ADDRESS}",
}
CLIENT_QUERY = f"client-ip={CLIENT_ADDRESS}&page=2"
BODY_PASSWORD = "tests-only-body-password"
FAILED_REQUEST_EVENTS = (
    "import io, json, sys, types\n"
    "import sentry_sdk\n"
    "from sentry_sdk.transport import Transport\n"
    "\n"
    "class Capture(Transport):\n"
    "    def __init__(self):\n"
    "        super().__init__()\n"
    "        self.events = []\n"
    "    def capture_envelope(self, envelope):\n"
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
    "from wsgiref.util import setup_testing_defaults\n"
    "from django.conf import settings\n"
    "from django.core.wsgi import get_wsgi_application\n"
    "from django.urls import path\n"
    "from django.views.decorators.csrf import csrf_exempt\n"
    "from apps.users.models import User\n"
    "\n"
    "def failing_view(request):\n"
    f"    request.user = User(email={CLIENT_EMAIL!r}, name='Ada')\n"
    "    raise RuntimeError('the view failed')\n"
    "\n"
    "urls = types.ModuleType('failing_urls')\n"
    "urls.urlpatterns = [path('fails/', csrf_exempt(failing_view))]\n"
    "sys.modules['failing_urls'] = urls\n"
    "settings.ROOT_URLCONF = 'failing_urls'\n"
    "environ = {'PATH_INFO': '/fails/', 'HTTP_HOST': 'api.tests.invalid',\n"
    "           'HTTP_X_FORWARDED_PROTO': 'https', 'wsgi.url_scheme': 'https',\n"
    f"           'REMOTE_ADDR': {CLIENT_ADDRESS!r}, 'REQUEST_METHOD': 'POST',\n"
    f"           'QUERY_STRING': {CLIENT_QUERY!r}}}\n"
    f"body = json.dumps({{'name': 'Ada', 'password': {BODY_PASSWORD!r}}}).encode()\n"
    "environ.update({'CONTENT_TYPE': 'application/json',\n"
    "                'CONTENT_LENGTH': str(len(body)),\n"
    "                'wsgi.input': io.BytesIO(body)})\n"
    f"for name, value in {CLIENT_HEADERS!r}.items():\n"
    "    environ['HTTP_' + name.upper().replace('-', '_')] = value\n"
    "setup_testing_defaults(environ)\n"
    "get_wsgi_application()(environ, lambda status, headers, exc_info=None: None)\n"
    "sentry_sdk.flush()\n"
    "print(json.dumps(capture.events))\n"
)
# Production with tracing on: a traced cache read whose key holds a session
# token, as the key of a cached_db session does. A cache that fails open
# answers it either way.
SESSION_SECRET = "tests-only-session-key"
TRACED_CACHE_READ = (
    "import json\n"
    "import sentry_sdk\n"
    "from sentry_sdk.transport import Transport\n"
    "\n"
    "class Capture(Transport):\n"
    "    def __init__(self):\n"
    "        super().__init__()\n"
    "        self.spans = []\n"
    "    def capture_envelope(self, envelope):\n"
    "        for item in envelope.items:\n"
    "            if item.type == 'span':\n"
    "                self.spans += item.payload.json['items']\n"
    "\n"
    "capture = Capture()\n"
    "real_init = sentry_sdk.init\n"
    "sentry_sdk.init = lambda **options: real_init(transport=capture, **options)\n"
    "import config.settings.production\n"
    "import django\n"
    "django.setup()\n"
    "from django.core.cache import cache\n"
    "with sentry_sdk.start_span(name='GET /api/v1/users/me/'):\n"
    "    try:\n"
    f"        cache.get('django.contrib.sessions.cache{SESSION_SECRET}')\n"
    "    except Exception:\n"
    "        pass\n"
    "sentry_sdk.flush()\n"
    "print(json.dumps(capture.spans))\n"
)

# Production with Sentry on: Celery beat sends a scheduled task. The broker is
# replaced by a list that keeps the options the task would carry.
BEAT_ENTRY = (
    "import json\n"
    "import sentry_sdk\n"
    "from sentry_sdk.transport import Transport\n"
    "\n"
    "class Capture(Transport):\n"
    "    def __init__(self):\n"
    "        super().__init__()\n"
    "        self.item_types = []\n"
    "    def capture_envelope(self, envelope):\n"
    "        self.item_types += [item.type for item in envelope.items]\n"
    "\n"
    "capture = Capture()\n"
    "real_init = sentry_sdk.init\n"
    "sentry_sdk.init = lambda **options: real_init(transport=capture, **options)\n"
    "import config.settings.production\n"
    "import django\n"
    "django.setup()\n"
    "from celery.beat import ScheduleEntry, Scheduler\n"
    "from celery.schedules import crontab\n"
    "from config.celery import app\n"
    "sent = []\n"
    "scheduler = Scheduler(app, lazy=True)\n"
    "scheduler.apply_async = lambda entry, **kwargs: sent.append(entry.options)\n"
    "scheduler.apply_entry(ScheduleEntry(name='nightly', task='core.tests.nightly',"
    " schedule=crontab(), app=app))\n"
    "sentry_sdk.flush()\n"
    "print(json.dumps(dict(types=capture.item_types, options=sent)))\n"
)

# Production with Sentry on: a query runs with a parameter, as a lookup by email
# or token does, and an event follows it. Its breadcrumbs keep the queries.
QUERY_PARAMETER = "tests-only-query-parameter"
EVENT_AFTER_A_QUERY = (
    "import json\n"
    "import sentry_sdk\n"
    "from sentry_sdk.transport import Transport\n"
    "\n"
    "class Capture(Transport):\n"
    "    def __init__(self):\n"
    "        super().__init__()\n"
    "        self.events = []\n"
    "    def capture_envelope(self, envelope):\n"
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
    "from django.db import connection\n"
    "with connection.cursor() as cursor:\n"
    f"    cursor.execute('SELECT %s', [{QUERY_PARAMETER!r}])\n"
    "sentry_sdk.capture_message('after the query')\n"
    "sentry_sdk.flush()\n"
    "print(json.dumps(capture.events))\n"
)


def _scrubbed[E](event: E) -> E:
    """scrub_event on a plain value, as the hook receives sentry-sdk's JSON."""
    return scrub_event(event, {})


def _scrubbed_span[S](span: S) -> S:
    """scrub_span on a plain value, as the hook receives sentry-sdk's JSON."""
    return scrub_span(span, {})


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


def test_scrub_event_filters_a_raw_json_body() -> None:
    raw = '{"password": "hunter-two", "name": "Ada"}'
    expected = {"password": FILTERED, "name": "Ada"}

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


def test_scrub_event_filters_a_raw_body_it_cannot_read() -> None:
    # Neither JSON nor a form: nothing shows that it holds no secret.
    raw = "a=b&c"

    assert _scrubbed({"request": {"data": raw}})["request"]["data"] == FILTERED


@pytest.mark.parametrize("raw", ['{"name":"Ada"}', "[1,2]", "page=2&q=tea%20time"])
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


def test_scrub_event_filters_email_and_name_in_stack_locals() -> None:
    event = _scrubbed(
        {
            "exception": {
                "values": [
                    {
                        "stacktrace": {
                            "frames": [
                                {
                                    "vars": {
                                        "email": "ada@tests.invalid",
                                        "name": "Ada",
                                        "retries": "3",
                                    },
                                },
                            ],
                        },
                    },
                ],
            },
        },
    )

    variables = event["exception"]["values"][0]["stacktrace"]["frames"][0]["vars"]
    assert variables["email"] == FILTERED
    assert variables["name"] == "Ada"
    assert variables["retries"] == "3"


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


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "<ASGIRequest: GET '/api/v1/users/?token=abc'>",
            f"<ASGIRequest: GET '/api/v1/users/?{FILTERED}'>",
        ),
        # Quoted with " when the path holds a ', and cut short by the SDK.
        (
            '<WSGIRequest: GET "/it\'s/?q=1&p=2">',
            f'<WSGIRequest: GET "/it\'s/?{FILTERED}">',
        ),
        ("<WSGIRequest: GET '/a/?token=ab", f"<WSGIRequest: GET '/a/?{FILTERED}"),
        # No query string: the request stays as it is, and so does text after it.
        (
            "<WSGIRequest: GET '/health/'> answered? yes",
            "<WSGIRequest: GET '/health/'> answered? yes",
        ),
    ],
)
def test_scrub_event_filters_the_query_string_of_a_request_variable(
    text: str, expected: str
) -> None:
    event = _scrubbed({"exception": {"values": [{"vars": {"req": text}}]}})
    assert event["exception"]["values"][0]["vars"]["req"] == expected


def test_a_scrubbed_task_event_holds_no_secret_anywhere() -> None:
    raw = json.dumps(_task_event())
    assert all(secret in raw for secret in (URL_SECRET, TOKEN_SECRET, DB_SECRET))

    sent = json.dumps(_scrubbed(_task_event()))

    assert [secret for secret in SECRETS if secret in sent] == []


def test_scrub_event_masks_the_credentials_of_a_url() -> None:
    # A password that contains "@": everything up to the last one goes.
    text = f"postgres://app:p@ss-{DB_SECRET}@db.tests.invalid:5432/app"
    expected = f"postgres://{FILTERED}@db.tests.invalid:5432/app"

    assert _scrubbed({"message": text}) == {"message": expected}


def test_scrub_event_keeps_text_without_url_credentials() -> None:
    # An "@" after the host is not a credential: in the path, the query or
    # the fragment, each right after the host.
    text = "https://app.tests.invalid/users/ada@tests.invalid"

    assert _scrubbed({"message": text}) == {"message": text}


# The names docs/security.md#error-tracking promises to filter: names that
# contain a secret word, credentials and client addresses matched whole, and
# our own header and body field. A literal list, not core.sentry's sets, so a
# name dropped from them fails here.
SECRET_NAMES = (
    *("api_token", "DB_PASSWORD", "clientSecret", "refresh_token", "password_hash"),
    *("X-Upload-Token", "api_key", "X-Api-Key", "credentials", "private_key"),
    *("sessionid", "Proxy-Authorization", "X_Forwarded_For", "remote_addr"),
    *("ip_address", "x-session-token", "code", "email"),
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


def _nest_event(holder: object, step: str | None) -> object:
    return [holder] if step is None else {step: holder}


@st.composite
def _events_with_a_secret(draw: DrawFn) -> dict[str, object]:
    name = draw(st.sampled_from(SECRET_NAMES).flatmap(_in_any_case))
    held = draw(st.sampled_from([LEAK, [LEAK], {"inner": LEAK}]))
    # The protocol's two shapes of a map: a dict and a list of [name, value].
    holder: object = draw(
        st.sampled_from([{name: held, "retries": 3}, [[name, held], ["retries", 3]]])
    )
    for step in draw(st.lists(st.sampled_from([*NESTING, None]), max_size=4)):
        # A function boundary keeps `holder` at object. Assigning the list or
        # dict here makes pyrefly infer a deeper type on every iteration.
        holder = _nest_event(holder, step)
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


@pytest.mark.parametrize("value", [None, "boom", ["a", "list"]])
def test_the_hooks_return_a_value_that_is_not_a_mapping_as_it_came(
    value: object,
) -> None:
    # sentry-sdk always passes a dict; anything else goes back untouched, and
    # the hook never raises inside the SDK.
    assert _scrubbed(value) is value
    assert _scrubbed_span(value) is value


def test_an_event_names_the_environment_and_release_production_sets(
    failed_task_event: dict[str, Any],
) -> None:
    assert failed_task_event["environment"] == SENTRY_ENVIRONMENT
    assert failed_task_event["release"] == RELEASE


def test_an_error_log_line_is_its_own_scrubbed_event(
    failed_task_run: dict[str, Any],
) -> None:
    # LoggingIntegration(event_level=ERROR): an ERROR record is an event too,
    # and before_send scrubs it like any other.
    [event] = [e for e in failed_task_run["events"] if "exception" not in e]
    assert event["level"] == "error"
    assert event["logentry"]["formatted"] == "report 7 failed"
    assert [secret for secret in SECRETS if secret in json.dumps(event)] == []


def test_a_traced_span_sends_no_secret_to_sentry() -> None:
    result = run_python(
        TRACED_SPAN,
        env={"SENTRY_DSN": FAKE_DSN, "SENTRY_TRACES_SAMPLE_RATE": "1.0"},
    )
    [span] = json.loads(result.stdout.splitlines()[-1])
    assert span["name"] == f"GET {MASKED_CALLBACK_URL}"
    assert span["attributes"]["db.password"]["value"] == FILTERED
    assert [secret for secret in SECRETS if secret in json.dumps(span)] == []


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


def test_a_key_that_is_not_text_names_no_secret_and_keeps_its_value_scrubbed() -> None:
    # sentry-sdk sends string keys; a hook that met another key must neither
    # raise (sentry-sdk drops the event) nor skip the value under it.
    event = _scrubbed({"extra": {7: f"redis://:{URL_SECRET}@cache", "token": "t"}})
    span = _scrubbed_span({"attributes": {7: "kept", "db.password": DB_SECRET}})

    assert event["extra"] == {7: f"redis://{FILTERED}@cache", "token": FILTERED}
    assert span["attributes"] == {7: "kept", "db.password": FILTERED}


def test_scrub_event_keeps_sdk_and_context_names() -> None:
    raw: dict[str, Any] = {
        "sdk": {
            "name": "sentry.python",
            "packages": [{"name": "sentry-sdk", "version": "3.1.0"}],
        },
        "contexts": {
            "os": {"name": "Linux"},
            "runtime": {"name": "CPython"},
        },
    }
    event = _scrubbed(raw)

    assert event["sdk"]["name"] == "sentry.python"
    assert event["sdk"]["packages"][0]["name"] == "sentry-sdk"
    assert event["contexts"]["os"]["name"] == "Linux"
    assert event["contexts"]["runtime"]["name"] == "CPython"


def test_scrub_span_keeps_otel_name_attributes() -> None:
    attributes = {
        "db.name": "app",
        "thread.name": "MainThread",
        "code.function.name": "failing_view",
    }

    assert _scrubbed_span({"attributes": attributes})["attributes"] == attributes


def test_scrub_span_tolerates_a_span_without_name_or_attributes() -> None:
    assert _scrubbed_span({"status": "ok"}) == {"status": "ok"}
    assert _scrubbed_span({"name": "GET /health/", "attributes": None}) == {
        "name": "GET /health/",
        "attributes": None,
    }


@pytest.fixture(scope="module")
def failed_task_run() -> dict[str, Any]:
    """What reaches the transport for the failed task of FAILED_TASK_EVENTS."""
    result = run_python(
        FAILED_TASK_EVENTS,
        env={
            "SENTRY_DSN": FAKE_DSN,
            "SENTRY_ENVIRONMENT": SENTRY_ENVIRONMENT,
            "APP_RELEASE": RELEASE,
        },
    )
    return json.loads(result.stdout.splitlines()[-1])


@pytest.fixture
def failed_task_event(failed_task_run: dict[str, Any]) -> dict[str, Any]:
    """The event Sentry sends for the exception of that task."""
    [event] = [e for e in failed_task_run["events"] if "exception" in e]
    return event


def test_a_failed_task_sends_no_secret_to_sentry(
    failed_task_event: dict[str, Any],
) -> None:
    event = failed_task_event
    [exception] = event["exception"]["values"]
    frame = exception["stacktrace"]["frames"][-1]
    assert exception["mechanism"]["type"] == "celery"
    assert frame["function"] == "failing_report"
    # stack_frame_variables is off: locals never leave the process.
    assert "vars" not in frame
    # The event names the task. Its arguments, which hold the callback URL with
    # its password, are not collected at all.
    assert event["extra"]["celery-job"] == {"task_name": "core.tests.failing_report"}
    assert exception["value"] == f"cannot reach {MASKED_BROKER_URL}"
    sent = json.dumps(event)
    assert [secret for secret in (*SECRETS, JWT_SECRET) if secret in sent] == []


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
    assert set(failed_task_run["types"]) == {"event"}
    [breadcrumb] = [
        crumb
        for crumb in failed_task_event["breadcrumbs"]["values"]
        if crumb.get("category") == "core.tests" and crumb["level"] == "info"
    ]
    assert breadcrumb["message"] == f"calling {MASKED_CALLBACK_URL}"


def test_production_starts_without_sentry_when_dsn_is_empty() -> None:
    assert run_python(IS_INITIALIZED).stdout.strip() == "False"


def test_production_without_sentry_answers_a_request_without_loading_it() -> None:
    result = run_python(REQUEST_WITHOUT_SENTRY)

    assert json.loads(result.stdout.splitlines()[-1]) == {
        "statuses": ["404 Not Found"],
        "loaded": False,
    }


def test_production_enables_sentry_when_dsn_is_set() -> None:
    result = run_python(IS_INITIALIZED, env={"SENTRY_DSN": FAKE_DSN})

    assert result.stdout.strip() == "True"


def test_a_failed_request_sends_sentry_neither_who_nor_where_the_client_is() -> None:
    # data_collection: no user_info, and the request headers that name a client
    # address or user are filtered (docs/security.md#error-tracking).
    result = run_python(FAILED_REQUEST_EVENTS, env={"SENTRY_DSN": FAKE_DSN})
    [event] = json.loads(result.stdout.splitlines()[-1])
    headers = event["request"]["headers"]

    assert event["exception"]["values"][0]["value"] == "the view failed"
    assert "user" not in event
    assert {name: headers[name] for name in CLIENT_HEADERS} == dict.fromkeys(
        CLIENT_HEADERS, FILTERED
    )
    # url_query_params filters the same client terms; http_bodies sends no
    # incoming body.
    assert parse_qsl(event["request"]["query_string"]) == [
        ("client-ip", FILTERED),
        ("page", "2"),
    ]
    assert "data" not in event["request"]
    # stack_frame_variables is off: the request object never rides in a frame.
    assert all(
        "vars" not in frame
        for frame in event["exception"]["values"][0]["stacktrace"]["frames"]
    )
    sent = json.dumps(event)
    assert CLIENT_ADDRESS not in sent
    assert CLIENT_EMAIL not in sent
    assert BODY_PASSWORD not in sent


@pytest.mark.valkey
def test_a_traced_cache_read_sends_sentry_no_cache_key(server_url: str) -> None:
    # A cache key can hold a session token: no cache span (cache_spans=False) and
    # no Redis span (RedisIntegration disabled) reaches Sentry with it. The read
    # reaches a real Valkey: redis-py makes its span only once it is connected.
    result = run_python(
        TRACED_CACHE_READ,
        env={
            "SENTRY_DSN": FAKE_DSN,
            "SENTRY_TRACES_SAMPLE_RATE": "1.0",
            "VALKEY_URL": server_url,
        },
    )
    spans = json.loads(result.stdout.splitlines()[-1])

    assert [span["name"] for span in spans] == ["GET /api/v1/users/me/"]
    assert SESSION_SECRET not in json.dumps(spans)


def test_a_beat_schedule_opens_no_sentry_cron_monitor() -> None:
    # CeleryIntegration(monitor_beat_tasks=False): beat is an optional profile,
    # and a scheduled task sends Sentry no check-in nor carries monitor headers.
    result = run_python(BEAT_ENTRY, env={"SENTRY_DSN": FAKE_DSN})
    sent = json.loads(result.stdout.splitlines()[-1])

    assert sent["types"] == []
    assert sent["options"] == [{}]


@pytest.mark.django_db
def test_an_event_after_a_query_sends_sentry_no_query_parameter() -> None:
    # data_collection database_query_data=False: the query breadcrumb keeps the
    # SQL, never the values bound to it. The query reaches the test database.
    database = connection.settings_dict
    result = run_python(
        EVENT_AFTER_A_QUERY,
        env={
            "SENTRY_DSN": FAKE_DSN,
            "POSTGRES_DB": database["NAME"],
            "POSTGRES_USER": database["USER"],
            "POSTGRES_PASSWORD": database["PASSWORD"],
            "POSTGRES_HOST": database["HOST"],
            "POSTGRES_PORT": str(database["PORT"]),
        },
    )
    [event] = json.loads(result.stdout.splitlines()[-1])
    queries = [
        crumb["message"]
        for crumb in event["breadcrumbs"]["values"]
        if crumb.get("category") == "query"
    ]

    assert "SELECT %s" in queries
    assert QUERY_PARAMETER not in json.dumps(event)
