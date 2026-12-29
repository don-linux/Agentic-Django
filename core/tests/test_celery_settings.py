from __future__ import annotations

import re
from pathlib import Path

import pytest

from config import celery_app
from core.tests.production_settings import database_env, load_settings, run_python

BASE_DIR = Path(__file__).resolve().parents[2]
SERVER = "redis://:tests-only-valkey-secret@cache:6379"
ONE_HOUR = 3600


def test_the_broker_is_database_one_of_the_same_valkey() -> None:
    broker_url = load_settings(
        "config.settings.base",
        "CELERY_BROKER_URL",
        env={"VALKEY_URL": SERVER},
    )["CELERY_BROKER_URL"]

    assert broker_url == f"{SERVER}/1"


# kombu reads the scheme in any case.
@pytest.mark.parametrize("scheme", ["rediss", "REDISS"])
def test_the_certificate_of_a_tls_broker_is_verified(scheme: str) -> None:
    # Celery alone would connect to any server: the URL is as a provider gives it.
    values = load_settings(
        "config.settings.base",
        "CELERY_BROKER_USE_SSL",
        env={"CELERY_BROKER_URL": f"{scheme}://:tests-only-secret@broker:6380"},
    )

    assert values["CELERY_BROKER_USE_SSL"] == {"ssl_cert_reqs": "required"}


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
    assert visibility_timeout == ONE_HOUR


def test_a_longer_time_limit_moves_the_redelivery_too() -> None:
    values = load_settings(
        "config.settings.base",
        "CELERY_BROKER_TRANSPORT_OPTIONS",
        env={"CELERY_TASK_TIME_LIMIT": "7200"},
    )

    options = values["CELERY_BROKER_TRANSPORT_OPTIONS"]
    assert options["visibility_timeout"] == 4 * ONE_HOUR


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
        # Celery runs the system checks, and one may do it with a project's models.
        "from django.db import connection\n"
        "connection.ensure_connection()\n"
        "celery_app.loader.import_default_modules()\n"
        "print('core.ping' in celery_app.tasks)\n",
        env=database_env(),
    )

    assert result.stdout.strip() == "True"
