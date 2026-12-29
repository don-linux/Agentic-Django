from __future__ import annotations

import importlib.util
import json
import logging
import logging.config
import sys
import uuid
from http import HTTPStatus
from pathlib import Path
from typing import TYPE_CHECKING
from typing import override

import pytest
import yaml

from core.logging import JsonFormatter
from core.logging import RequestIdFilter
from core.middleware import NO_REQUEST_ID
from core.middleware import request_id_var

if TYPE_CHECKING:
    from collections.abc import Iterator
    from types import ModuleType

    from django.test import Client
    from django.test import RequestFactory

# Any user id: the formatter copies the record's extra as it is.
USER_ID = 7
GUNICORN_CONF = Path(__file__).resolve().parents[2] / "docker/prod/gunicorn.conf.py"


def _boom() -> None:
    msg = "boom"
    raise ValueError(msg)


def _record(*, with_exception: bool = False) -> logging.LogRecord:
    exc_info = None
    if with_exception:
        try:
            _boom()
        except ValueError:
            exc_info = sys.exc_info()
    record = logging.LogRecord(
        name="tests.logging",
        level=logging.ERROR if with_exception else logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="hello %s",
        args=("world",),
        exc_info=exc_info,
    )
    record.user_id = USER_ID
    return record


def _with_request_id(record: logging.LogRecord, request_id: str) -> logging.LogRecord:
    token = request_id_var.set(request_id)
    try:
        RequestIdFilter().filter(record)
    finally:
        request_id_var.reset(token)
    return record


def test_json_formatter_writes_an_extra_json_cannot_encode_as_text(
    rf: RequestFactory,
) -> None:
    # django.request logs each 4xx and 5xx with extra={"request": request}.
    record = _record()
    record.request = rf.get("/missing/")

    entry = json.loads(JsonFormatter().format(record))

    assert entry["request"] == "<WSGIRequest: GET '/missing/'>"


def test_json_formatter_writes_one_object_with_request_id_and_extra() -> None:
    entry = json.loads(JsonFormatter().format(_with_request_id(_record(), "abc123")))

    assert entry["message"] == "hello world"
    assert entry["level"] == "INFO"
    assert entry["logger"] == "tests.logging"
    assert entry["request_id"] == "abc123"
    assert entry["user_id"] == USER_ID
    assert entry["timestamp"].endswith("Z")
    assert "exc_info" not in entry


def test_json_formatter_includes_the_process_the_traceback_and_the_stack() -> None:
    record = _record(with_exception=True)
    record.stack_info = "Stack (most recent call last):"

    entry = json.loads(JsonFormatter().format(record))

    assert entry["process"] == record.process
    assert "ValueError: boom" in entry["exc_info"]
    assert entry["stack_info"] == "Stack (most recent call last):"


def _gunicorn_conf() -> ModuleType:
    spec = importlib.util.spec_from_file_location("gunicorn_conf", GUNICORN_CONF)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _access_record(atoms: dict[str, object]) -> logging.LogRecord:
    # As gunicorn's Logger.access logs a request: the format, with the atoms.
    return logging.LogRecord(
        "gunicorn.access",
        logging.INFO,
        "",
        0,
        _gunicorn_conf().access_log_format,
        (atoms,),
        None,
    )


def test_gunicorn_access_log_drops_the_health_probe() -> None:
    skip = _gunicorn_conf().SkipHealthAccessLog()

    assert not skip.filter(_access_record(_access_atoms("/health/")))
    assert not skip.filter(_access_record(_access_atoms("/health/live/")))
    assert not skip.filter(_access_record(_access_atoms("/health/", method="HEAD")))
    assert skip.filter(_access_record(_access_atoms("/api/v1/users/me/")))
    assert skip.filter(_access_record(_access_atoms("/health/", method="POST")))


@pytest.mark.parametrize("header", ["a", "f", "{x-forwarded-for}i"])
def test_a_probe_request_line_in_a_header_keeps_the_request_in_the_log(
    header: str,
) -> None:
    # The User-Agent, the Referer and X-Forwarded-For are in the same line, with
    # their double quotes escaped: '"GET /health/ ' survives the escaping.
    atoms = _access_atoms("/api/v1/users/me/") | {header: '\\"GET /health/ HTTP/1.1'}
    skip = _gunicorn_conf().SkipHealthAccessLog()

    assert skip.filter(_access_record(atoms))


_GUNICORN_ENV = (
    "DOCKER_PROD_DJANGO_GUNICORN_WORKERS",
    "DOCKER_PROD_DJANGO_GUNICORN_THREADS",
    "DOCKER_PROD_DJANGO_GUNICORN_TIMEOUT",
    "DOCKER_PROD_DJANGO_GUNICORN_GRACEFUL_TIMEOUT",
)


@pytest.mark.parametrize(
    ("values", "expected"),
    [
        (("5", "2", "60", "40"), (5, 2, 60, 40)),
        # A line left empty in the .env keeps the default.
        (("", "", "", ""), (3, 3, 30, 25)),
    ],
)
def test_gunicorn_conf_reads_the_environment(
    monkeypatch: pytest.MonkeyPatch,
    values: tuple[str, ...],
    expected: tuple[int, ...],
) -> None:
    for name, value in zip(_GUNICORN_ENV, values, strict=True):
        monkeypatch.setenv(name, value)

    conf = _gunicorn_conf()

    actual = (conf.workers, conf.threads, conf.timeout, conf.graceful_timeout)
    assert actual == expected


def test_a_stopping_web_process_answers_its_requests_before_docker_kills_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("DOCKER_PROD_DJANGO_GUNICORN_GRACEFUL_TIMEOUT", raising=False)
    compose = yaml.safe_load((GUNICORN_CONF.parent / "compose.yaml").read_text())
    grace = compose["services"]["django"]["stop_grace_period"]

    assert _gunicorn_conf().graceful_timeout < int(grace.removesuffix("s"))


class _Collect(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []

    @override
    def emit(self, record: logging.LogRecord) -> None:
        self.records.append(record)


@pytest.mark.django_db
def test_a_response_django_logs_keeps_the_request_id(client: Client) -> None:
    # Django logs a 4xx (django.request) after the middleware chain returned.
    request_id = uuid.uuid4().hex
    handler = _Collect()
    handler.addFilter(RequestIdFilter())
    logger = logging.getLogger("django.request")
    logger.addHandler(handler)
    try:
        response = client.get("/api/v1/users/me/", headers={"X-Request-ID": request_id})
    finally:
        logger.removeHandler(handler)
    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert request_id_var.get() == NO_REQUEST_ID
    (record,) = handler.records
    assert getattr(record, "request_id", None) == request_id


def test_the_configured_console_handler_writes_the_request_id() -> None:
    # Django applied settings.LOGGING at setup; every line, text or json, goes
    # through its console handler.
    (console,) = [
        handler
        for handler in logging.getLogger().handlers
        if handler.get_name() == "console"
    ]
    record = _record()
    token = request_id_var.set("rid-console")
    try:
        assert console.filter(record)
    finally:
        request_id_var.reset(token)

    assert "rid-console" in console.format(record)


@pytest.fixture
def restore_logging() -> Iterator[None]:
    # The test configures the process's loggers as gunicorn's master does.
    loggers = [
        logging.getLogger(name) for name in ("", "gunicorn.error", "gunicorn.access")
    ]
    saved = [
        (logger, logger.handlers[:], logger.level, logger.propagate, logger.filters[:])
        for logger in loggers
    ]
    yield
    for logger, handlers, level, propagate, filters in saved:
        logger.handlers[:] = handlers
        logger.filters[:] = filters
        logger.setLevel(level)
        logger.propagate = propagate


def _configure_gunicorn(
    monkeypatch: pytest.MonkeyPatch, log_format: str | None
) -> ModuleType:
    if log_format is None:
        monkeypatch.delenv("DJANGO_LOG_FORMAT", raising=False)
    else:
        monkeypatch.setenv("DJANGO_LOG_FORMAT", log_format)
    monkeypatch.setenv("APP_RELEASE", "abc1234")
    conf = _gunicorn_conf()
    # What gunicorn's Logger.setup does with logconfig_dict: its defaults, then
    # the file's sections (https://docs.gunicorn.org/en/stable/settings.html#logconfig-dict).
    logging.config.dictConfig(
        {"version": 1, "disable_existing_loggers": False}
        | getattr(conf, "logconfig_dict", {})
    )
    conf.on_starting(None)
    return conf


def _access_atoms(path: str, query: str = "", method: str = "GET") -> dict[str, object]:
    # gunicorn's atoms for one request (gunicorn.glogging.Logger.atoms), with the
    # double quotes of text values escaped as its SafeAtoms does.
    raw_uri = f"{path}?{query}" if query else path
    return {
        "h": "172.18.0.1",
        "l": "-",
        "u": "-",
        "t": "[06/Dec/2026:04:09:39 +0000]",
        "r": f"{method} {raw_uri} HTTP/1.0",
        "s": "200",
        "m": method,
        "U": path,
        "q": query,
        "b": "42",
        "B": 42,
        "f": "-",
        "a": 'agent \\"quoted\\"',
        "D": 12000,
        "{x-forwarded-for}i": "203.0.113.7",
        "{x-request-id}o": "rid-123",
    }


@pytest.mark.usefixtures("restore_logging")
def test_gunicorn_writes_json_lines(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    # Unset is production's default (ProductionEnv.DJANGO_LOG_FORMAT): json.
    conf = _configure_gunicorn(monkeypatch, None)
    access = logging.getLogger("gunicorn.access")

    access.info(conf.access_log_format, _access_atoms("/api/v1/users/me/", "page=2"))
    access.info(conf.access_log_format, _access_atoms("/health/"))
    access.info("A line without a request")
    logging.getLogger("gunicorn.error").info("Booting worker with pid: %s", 7)

    out, err = capsys.readouterr()
    access_line, plain_line = [json.loads(line) for line in out.splitlines()]
    (error_line,) = [json.loads(line) for line in err.splitlines()]
    assert access_line == access_line | {
        "logger": "gunicorn.access",
        "message": "GET /api/v1/users/me/ 200",
        "request_id": "rid-123",
        "release": "abc1234",
        "method": "GET",
        "path": "/api/v1/users/me/",
        "query": "page=2",
        "status": "200",
        "bytes": 42,
        "duration_us": 12000,
        "user_agent": 'agent "quoted"',
        "forwarded_for": "203.0.113.7",
    }
    assert plain_line["message"] == "A line without a request"
    assert "method" not in plain_line
    assert error_line == error_line | {
        "logger": "gunicorn.error",
        "level": "INFO",
        "message": "Booting worker with pid: 7",
        "release": "abc1234",
    }


@pytest.mark.usefixtures("restore_logging")
def test_gunicorn_text_format_keeps_its_own_lines(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    conf = _configure_gunicorn(monkeypatch, "text")

    assert not hasattr(conf, "logconfig_dict")
    line = conf.access_log_format % _access_atoms("/api/v1/users/me/")
    # The client of the proxy's header, not the proxy, and the id of the response.
    assert line.startswith("203.0.113.7 ")
    assert "rid=rid-123" in line
