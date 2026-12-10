"""docker/prod/healthcheck.py: what Docker records as the django container's health."""

from __future__ import annotations

import importlib.util
import threading
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler
from http.server import ThreadingHTTPServer
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from core.tests.sockets import hanging_tcp_server

if TYPE_CHECKING:
    from collections.abc import Generator
    from types import ModuleType

SCRIPT = Path(__file__).resolve().parents[2] / "docker" / "prod" / "healthcheck.py"
# Short, so the hung-server case ends quickly; the script's own is 3 seconds.
TIMEOUT_SECONDS = 0.2


@pytest.fixture
def healthcheck(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    spec = importlib.util.spec_from_file_location("healthcheck", SCRIPT)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "_TIMEOUT_SECONDS", TIMEOUT_SECONDS)
    return module


@contextmanager
def _django(status: int, body: bytes) -> Generator[tuple[int, list[str]]]:
    """Answer every GET with `status` and `body`; yield the port and the paths asked."""
    paths: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            paths.append(self.path)
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_address[1], paths
    finally:
        server.shutdown()
        server.server_close()


def _probe_stderr(capsys: pytest.CaptureFixture[str]) -> str:
    """What the script wrote to stderr, without the test server's request log."""
    lines = capsys.readouterr().err.splitlines(keepends=True)
    return "".join(line for line in lines if not line.startswith("127.0.0.1 - "))


def _probe(healthcheck: ModuleType, monkeypatch: pytest.MonkeyPatch, port: int) -> int:
    monkeypatch.setattr(healthcheck, "_PORT", port)
    return healthcheck.main()


@pytest.mark.parametrize(
    ("answer", "outcome"),
    [
        ((200, b"ok\n"), (0, "")),
        # /health/ answers 503 with what failed: Docker shows the status.
        ((503, b"database unavailable\n"), (1, "HTTP 503\n")),
        # Both the status and the body count, as the script's docstring says.
        ((500, b"ok\n"), (1, "HTTP 500\n")),
        # A 200 from anything but the probe (a proxy's page, a redirect target).
        ((200, b"<html>"), (1, "HTTP 200\n")),
    ],
)
def test_only_the_readiness_ok_is_healthy(
    healthcheck: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    answer: tuple[int, bytes],
    outcome: tuple[int, str],
) -> None:
    with _django(*answer) as (port, paths):
        exit_code = _probe(healthcheck, monkeypatch, port)

    # Readiness: the probe that queries the database and pings Valkey.
    assert paths == ["/health/"]
    assert (exit_code, _probe_stderr(capsys)) == outcome


def test_nothing_listening_is_unhealthy(
    healthcheck: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with _django(200, b"ok\n") as (port, _):
        pass

    assert _probe(healthcheck, monkeypatch, port) == 1
    assert _probe_stderr(capsys) == "connection failed\n"


def test_a_hung_server_is_unhealthy_after_the_timeout(
    healthcheck: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with hanging_tcp_server() as server:
        assert _probe(healthcheck, monkeypatch, server.port) == 1

    assert _probe_stderr(capsys) == "connection failed\n"
    # The probe gave up by itself, before the server hung up.
    assert server.hung_up_on == 0
