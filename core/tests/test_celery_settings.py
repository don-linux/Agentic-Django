from __future__ import annotations

import re
import socketserver
import ssl
import threading
from pathlib import Path

import pytest
from kombu import Connection
from kombu.exceptions import OperationalError

from config import celery_app
from core.tests.production_settings import load_settings
from core.tests.production_settings import run_python
from core.tests.starttls_server import HOST
from core.tests.starttls_server import self_signed_certificate

BASE_DIR = Path(__file__).resolve().parents[2]
SERVER = "redis://:tests-only-valkey-secret@cache:6379"
ONE_HOUR = 3600
SETTINGS_MODULES = [
    "config.settings.base",
    "config.settings.local",
    "config.settings.production",
]


@pytest.mark.parametrize("module", SETTINGS_MODULES)
def test_the_broker_is_database_one_of_the_same_valkey(module: str) -> None:
    broker_url = load_settings(
        module,
        "CELERY_BROKER_URL",
        env={"VALKEY_URL": SERVER},
    )["CELERY_BROKER_URL"]

    assert broker_url == f"{SERVER}/1"


# kombu reads the scheme in any case.
@pytest.mark.parametrize("scheme", ["rediss", "REDISS"])
def test_a_tls_broker_with_an_untrusted_certificate_is_refused(
    tmp_path: Path, scheme: str
) -> None:
    # Celery alone would connect to it: the URL is as a provider gives it.
    cert, key = self_signed_certificate(tmp_path)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(cert, key)
    with socketserver.TCPServer((HOST, 0), socketserver.BaseRequestHandler) as server:
        server.socket = context.wrap_socket(server.socket, server_side=True)
        threading.Thread(target=server.serve_forever).start()
        values = load_settings(
            "config.settings.base",
            "CELERY_BROKER_URL",
            "CELERY_BROKER_USE_SSL",
            env={
                "CELERY_BROKER_URL": f"{scheme}://:secret@{HOST}:{server.server_address[1]}"
            },
        )
        broker = Connection(
            values["CELERY_BROKER_URL"], ssl=values["CELERY_BROKER_USE_SSL"]
        )
        with (
            broker,
            pytest.raises(OperationalError, match="CERTIFICATE_VERIFY_FAILED"),
        ):
            broker.ensure_connection(max_retries=1, timeout=1)
        server.shutdown()


def test_an_explicit_broker_url_replaces_the_built_one() -> None:
    elsewhere = "rediss://broker.tests.invalid:6380/4"

    broker_url = load_settings(
        "config.settings.base",
        "CELERY_BROKER_URL",
        env={"CELERY_BROKER_URL": elsewhere},
    )["CELERY_BROKER_URL"]

    assert broker_url == elsewhere


def test_importing_the_package_keeps_production_as_the_default_settings() -> None:
    # config/__init__.py runs before config/wsgi.py: the two defaults must agree,
    # or a bare `gunicorn config.wsgi` would start with other settings.
    result = run_python(
        "import os\nimport config\nprint(os.environ['DJANGO_SETTINGS_MODULE'])\n",
    )

    assert result.stdout.strip() == "config.settings.production"


def test_time_limits_are_below_the_visibility_timeout() -> None:
    conf = celery_app.conf
    visibility_timeout = conf.broker_transport_options["visibility_timeout"]

    # Otherwise a task that is still running would be delivered to another worker.
    assert 0 < conf.task_soft_time_limit < conf.task_time_limit < visibility_timeout
    assert visibility_timeout == conf.visibility_timeout == ONE_HOUR


def test_a_longer_time_limit_moves_the_redelivery_too() -> None:
    values = load_settings(
        "config.settings.base",
        "CELERY_BROKER_TRANSPORT_OPTIONS",
        env={"CELERY_TASK_TIME_LIMIT": "7200"},
    )

    options = values["CELERY_BROKER_TRANSPORT_OPTIONS"]
    assert options["visibility_timeout"] == 4 * ONE_HOUR


@pytest.mark.parametrize("module", SETTINGS_MODULES)
def test_eager_mode_exists_only_in_the_test_settings(module: str) -> None:
    result = run_python(
        "import importlib, sys\n"
        "module = importlib.import_module(sys.argv[1])\n"
        "print(getattr(module, 'CELERY_TASK_ALWAYS_EAGER', False))\n",
        module,
    )

    assert result.stdout.strip() == "False"


def test_a_stopping_worker_finishes_its_tasks_before_docker_kills_it() -> None:
    compose = (BASE_DIR / "docker/prod/compose.yaml").read_text()
    grace = re.search(r"DOCKER_PROD_CELERY_WORKER_STOP_GRACE_PERIOD:-(\d+)s", compose)
    timeout = load_settings(
        "config.settings.production", "CELERY_WORKER_SOFT_SHUTDOWN_TIMEOUT"
    )["CELERY_WORKER_SOFT_SHUTDOWN_TIMEOUT"]

    assert grace is not None
    assert 0 < timeout < int(grace.group(1))


def test_the_worker_finds_the_tasks_of_every_app() -> None:
    # A worker imports no task module itself: Celery's autodiscovery, on the
    # worker's import of its default modules, registers each app's tasks.py.
    result = run_python(
        # As `celery -A config worker`: the package picks the settings first.
        "from config import celery_app\n"
        "import django\n"
        "django.setup()\n"
        "celery_app.loader.import_default_modules()\n"
        "print('core.ping' in celery_app.tasks)\n",
    )

    assert result.stdout.strip() == "True"
