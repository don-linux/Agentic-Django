"""
What reaches Sentry: production's settings in a new process, and a transport that
keeps what would be sent.

See docs/security.md#error-tracking.
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from django.db import connection

from core.logging import REQUEST_ID_HEADER
from core.sentry import FILTERED
from core.sentry import before_send
from core.tests.production_settings import FAKE_DSN
from core.tests.production_settings import run_python

# Throwaway values that must never reach Sentry.
SECRETS = {
    name: f"tests-only-{name}"
    for name in ("url", "token", "local", "body", "query", "header", "cookie", "sql")
}
CLIENT_ADDRESS = "203.0.113.9"
CLIENT_EMAIL = "ada@tests.invalid"
BROKER_HOST = "valkey.tests.invalid:6379/1"
BROKER_URL = f"redis://:{SECRETS['url']}@{BROKER_HOST}"
MASKED_BROKER_URL = f"redis://{FILTERED}@{BROKER_HOST}"
REQUEST_ID = "tests-request-7"
IS_INITIALIZED = (
    "import config.settings.production, sentry_sdk\nprint(sentry_sdk.is_initialized())"
)

CAPTURE = """
import json, logging, sys, types
import sentry_sdk
from sentry_sdk.transport import Transport

sent = {"events": [], "spans": [], "types": []}

class Capture(Transport):
    def capture_envelope(self, envelope):
        for item in envelope.items:
            sent["types"].append(item.type)
            if item.type == "event":
                sent["events"].append(item.payload.json)
            if item.type == "span":
                sent["spans"] += item.payload.json["items"]

real_init = sentry_sdk.init
sentry_sdk.init = lambda **options: real_init(transport=Capture(), **options)
import config.settings.production
import django
django.setup()
"""
# A request with something private in every part, whose view logs, calls another
# server and fails.
FAILING_REQUEST = f"""
import contextlib, http.client, io
from wsgiref.util import setup_testing_defaults
from django.conf import settings
from django.core.wsgi import get_wsgi_application
from django.urls import path
from django.views.decorators.csrf import csrf_exempt
from apps.users.models import User
from core.tests.sockets import hanging_tcp_server

@csrf_exempt
def failing_view(request):
    request.user = User(email={CLIENT_EMAIL!r}, name="Ada")
    password = {SECRETS["local"]!r}
    logging.getLogger("core.tests").warning(
        "calling", extra={{"api_token": {SECRETS["token"]!r}, "request": request}}
    )
    with hanging_tcp_server() as server, contextlib.suppress(TimeoutError):
        # The SDK reports the call once an answer is awaited.
        call = http.client.HTTPConnection("127.0.0.1", server.port, timeout=0.2)
        call.request("GET", "/verify?code={SECRETS["query"]}")
        call.getresponse()
    raise RuntimeError("cannot reach {BROKER_URL}")

urls = types.ModuleType("failing_urls")
urls.urlpatterns = [path("fails/", failing_view)]
sys.modules["failing_urls"] = urls
settings.ROOT_URLCONF = "failing_urls"
body = json.dumps({{"password": {SECRETS["body"]!r}}}).encode()
environ = {{
    "PATH_INFO": "/fails/", "REQUEST_METHOD": "POST", "wsgi.url_scheme": "https",
    "HTTP_HOST": "api.tests.invalid", "HTTP_X_FORWARDED_PROTO": "https",
    "REMOTE_ADDR": {CLIENT_ADDRESS!r}, "HTTP_X_FORWARDED_FOR": {CLIENT_ADDRESS!r},
    "HTTP_X_REQUEST_ID": {REQUEST_ID!r},
    "QUERY_STRING": "code={SECRETS["query"]}&email={CLIENT_EMAIL}",
    "HTTP_REFERER": "https://app.tests.invalid/?key={SECRETS["query"]}",
    "HTTP_X_SESSION_TOKEN": {SECRETS["header"]!r},
    "HTTP_X_HOOK_SIGNATURE": {SECRETS["header"]!r},
    "HTTP_COOKIE": "theme={SECRETS["cookie"]}",
    "CONTENT_TYPE": "application/json", "CONTENT_LENGTH": str(len(body)),
    "wsgi.input": io.BytesIO(body),
}}
setup_testing_defaults(environ)
get_wsgi_application()(environ, lambda *args: None)
"""
# A worker's task that fails while it holds secrets.
FAILING_TASK = f"""
from celery import shared_task

@shared_task(name="core.tests.failing_report")
def failing_report(*, callback_url):
    logging.getLogger("core.tests").info("calling %s", callback_url)
    logging.getLogger("core.tests").error("report failed")
    raise RuntimeError("cannot reach " + callback_url)

# As in `manage.py anonymize_user <address>`.
sys.argv.append({CLIENT_EMAIL!r})
failing_report.apply(
    kwargs=dict(callback_url={BROKER_URL!r}),
    headers={{{REQUEST_ID_HEADER!r}: {REQUEST_ID!r}}},
)
"""
BEAT_ENTRY = """
from celery.beat import ScheduleEntry, Scheduler
from celery.schedules import crontab
from config.celery import app

scheduler = Scheduler(app, lazy=True)
scheduler.apply_async = lambda entry, **kwargs: sent.update(options=entry.options)
scheduler.apply_entry(
    ScheduleEntry(name="nightly", task="core.ping", schedule=crontab(), app=app)
)
"""
TRACED_CACHE_READ = f"""
from django.core.cache import cache
with sentry_sdk.start_span(name="GET /api/v1/users/me/"):
    cache.get("{SECRETS["token"]}")
"""
EVENT_AFTER_A_QUERY = f"""
from django.db import connection
with connection.cursor() as cursor:
    cursor.execute("SELECT %s", [{SECRETS["sql"]!r}])
sentry_sdk.capture_message("after the query")
"""


def _sent(script: str, **env: str) -> dict[str, Any]:
    """Return what production sends to Sentry while `script` runs."""
    result = run_python(
        f"{CAPTURE}{script}\nsentry_sdk.flush()\nprint(json.dumps(sent))",
        env={"SENTRY_DSN": FAKE_DSN, "VALKEY_URL": "redis://127.0.0.1:1", **env},
    )
    return json.loads(result.stdout.splitlines()[-1])


def _leaks(sent: object) -> list[str]:
    text = json.dumps(sent)
    private = [*SECRETS.values(), CLIENT_ADDRESS, CLIENT_EMAIL]
    return [value for value in private if value in text]


@pytest.fixture(scope="module")
def failed_request() -> dict[str, Any]:
    return _sent(FAILING_REQUEST, SENTRY_TRACES_SAMPLE_RATE="1.0")


@pytest.fixture(scope="module")
def failed_task() -> dict[str, Any]:
    return _sent(FAILING_TASK, SENTRY_ENVIRONMENT="tests", APP_RELEASE="abc123")


def test_a_failed_request_sends_nothing_private(failed_request: dict[str, Any]) -> None:
    [event] = failed_request["events"]

    assert _leaks(failed_request) == []
    # What is left still says what failed, and where.
    [exception] = event["exception"]["values"]
    assert exception["value"] == f"cannot reach {MASKED_BROKER_URL}"
    assert exception["stacktrace"]["frames"][-1]["function"] == "failing_view"
    assert event["request"]["url"] == "https://api.tests.invalid/fails/"
    assert event["request"]["headers"]["X-Request-Id"] == REQUEST_ID
    assert "http" in [crumb["type"] for crumb in event["breadcrumbs"]["values"]]
    assert [span for span in failed_request["spans"] if "/verify" in json.dumps(span)]


def test_a_caller_cannot_turn_tracing_on() -> None:
    sent = _sent(
        FAILING_REQUEST.replace(
            "environ = {",
            f'environ = {{"HTTP_SENTRY_TRACE": "{"a" * 32}-{"b" * 16}-1",',
        ),
        SENTRY_TRACES_SAMPLE_RATE="0.0",
    )

    assert len(sent["events"]) == 1
    assert sent["spans"] == []


def test_a_failed_request_reports_its_id(failed_request: dict[str, Any]) -> None:
    [event] = failed_request["events"]

    assert event["tags"]["request_id"] == REQUEST_ID


def test_a_failed_task_sends_nothing_private(failed_task: dict[str, Any]) -> None:
    [logged, raised] = failed_task["events"]

    assert _leaks(failed_task) == []
    assert logged["logentry"]["formatted"] == "report failed"
    # The task's name, without its arguments.
    assert raised["extra"]["celery-job"] == {"task_name": "core.tests.failing_report"}
    assert (raised["environment"], raised["release"]) == ("tests", "abc123")
    # The request that enqueued it.
    assert raised["tags"]["request_id"] == REQUEST_ID


def test_log_lines_reach_sentry_only_as_breadcrumbs(
    failed_task: dict[str, Any],
) -> None:
    # Sentry logs are a channel of their own that before_send never sees.
    assert set(failed_task["types"]) == {"event"}
    messages = [
        crumb["message"]
        for crumb in failed_task["events"][-1]["breadcrumbs"]["values"]
        if crumb.get("category") == "core.tests"
    ]
    assert messages[0] == f"calling {MASKED_BROKER_URL}"


def test_a_beat_schedule_opens_no_cron_monitor() -> None:
    sent = _sent(BEAT_ENTRY)

    assert (sent["types"], sent["options"]) == ([], {})


@pytest.mark.valkey
def test_a_traced_cache_read_sends_no_cache_key(server_url: str) -> None:
    # A real Valkey: redis-py makes its span only once it is connected.
    sent = _sent(
        TRACED_CACHE_READ, SENTRY_TRACES_SAMPLE_RATE="1.0", VALKEY_URL=server_url
    )

    assert [span["name"] for span in sent["spans"]] == ["GET /api/v1/users/me/"]
    assert _leaks(sent) == []


@pytest.mark.django_db
def test_a_query_breadcrumb_has_no_parameters() -> None:
    database = connection.settings_dict
    sent = _sent(
        EVENT_AFTER_A_QUERY,
        POSTGRES_DB=database["NAME"],
        POSTGRES_USER=database["USER"],
        POSTGRES_PASSWORD=database["PASSWORD"],
        POSTGRES_HOST=database["HOST"],
        POSTGRES_PORT=str(database["PORT"]),
    )
    crumbs = sent["events"][0]["breadcrumbs"]["values"]

    assert "SELECT %s" in [crumb["message"] for crumb in crumbs]
    assert _leaks(sent) == []


@pytest.mark.parametrize(
    "name",
    [
        *("DB_PASSWORD", "refresh_token", "clientSecret", "Authorization"),
        *("Set-Cookie", "api_key", "X-API-Key", "code", "Key", "email", "session_key"),
    ],
)
def test_a_value_under_a_secret_name_is_filtered(name: str) -> None:
    event = before_send({"extra": {"steps": [{name: "x", "retries": 3}]}}, {})

    assert event["extra"] == {"steps": [{name: FILTERED, "retries": 3}]}


@pytest.mark.parametrize("name", ["status_code", "key_id", "email_count", "name"])
def test_a_name_that_only_contains_a_short_word_is_kept(name: str) -> None:
    assert before_send({"extra": {name: 7}}, {}) == {"extra": {name: 7}}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        # A password that contains "@": everything up to the last one goes.
        ("postgres://app:p@ss@db:5432/app", f"postgres://{FILTERED}@db:5432/app"),
        # An "@" after the host is not a credential.
        ("https://app.tests/users/ada@x.invalid", None),
    ],
)
def test_the_credentials_of_a_url_are_filtered(text: str, expected: str | None) -> None:
    assert before_send({"message": text}, {}) == {"message": expected or text}


@pytest.mark.parametrize(("dsn", "expected"), [("", "False"), (FAKE_DSN, "True")])
def test_sentry_is_on_only_with_a_dsn(dsn: str, expected: str) -> None:
    result = run_python(IS_INITIALIZED, env={"SENTRY_DSN": dsn})

    assert result.stdout.strip() == expected


def test_production_without_a_dsn_never_loads_the_sdk() -> None:
    result = run_python(
        "import sys\nimport config.settings.production\nimport django\n"
        "django.setup()\nimport config.wsgi\nprint('sentry_sdk' in sys.modules)"
    )

    assert result.stdout.strip() == "False"
