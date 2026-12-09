from __future__ import annotations

import re
from pathlib import Path

import pytest
from django.core.exceptions import ImproperlyConfigured
from kombu import Connection

from config import celery_app
from config.settings.base import build_broker_url
from config.settings.base import check_task_time_limits
from core.tests.production_settings import SettingsRefusedError
from core.tests.production_settings import load_settings
from core.tests.production_settings import run_python

BASE_DIR = Path(__file__).resolve().parents[2]
# Long enough for the production guard (config/settings/guards.py).
VALKEY_SECRET = "tests-only-valkey-secret-never-used-anywhere"
SERVER = "redis://cache.tests.invalid:6379"
HOST = "cache.tests.invalid"
BROKER_DB = 1
ONE_HOUR = 3600
SETTINGS_MODULES = [
    "config.settings.base",
    "config.settings.local",
    "config.settings.production",
]


def _broker_url(*, username: str = "", password: str = VALKEY_SECRET) -> str:
    return build_broker_url(
        url=SERVER,
        db=BROKER_DB,
        username=username,
        password=password,
    )


def test_the_broker_url_carries_the_database_and_the_password() -> None:
    connection = Connection(_broker_url())

    assert connection.transport_cls == "redis"
    assert connection.hostname == HOST
    assert connection.virtual_host == str(BROKER_DB)
    assert connection.password == VALKEY_SECRET


def test_the_broker_url_has_no_credentials_when_there_are_none() -> None:
    assert _broker_url(password="") == f"{SERVER}/{BROKER_DB}"


def test_a_username_with_reserved_characters_survives_the_url() -> None:
    awkward = "ops/queue:1@team"

    connection = Connection(_broker_url(username=awkward))

    assert connection.userid == awkward
    assert connection.password == VALKEY_SECRET
    assert connection.hostname == HOST


def test_a_password_with_reserved_characters_survives_the_url() -> None:
    awkward = "p@ss:w/rd?#%&+ and spaces"

    connection = Connection(_broker_url(password=awkward))

    assert connection.password == awkward
    assert connection.hostname == HOST
    assert connection.virtual_host == str(BROKER_DB)


@pytest.mark.parametrize("module", SETTINGS_MODULES)
def test_the_broker_is_database_one_of_the_same_valkey(module: str) -> None:
    broker_url = load_settings(
        module,
        "CELERY_BROKER_URL",
        env={"VALKEY_URL": SERVER, "VALKEY_PASSWORD": VALKEY_SECRET},
    )["CELERY_BROKER_URL"]

    assert broker_url == f"redis://:{VALKEY_SECRET}@{HOST}:6379/{BROKER_DB}"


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


@pytest.mark.parametrize(
    ("soft", "hard"),
    # Each bound of 0 < soft < hard < visibility_timeout, met exactly.
    [(0, 1800), (1800, 1800), (1500, 3600)],
)
def test_limits_that_would_redeliver_a_running_task_are_refused(
    soft: int,
    hard: int,
) -> None:
    with pytest.raises(ImproperlyConfigured, match="CELERY_TASK_TIME_LIMIT"):
        check_task_time_limits(soft=soft, hard=hard, visibility_timeout=ONE_HOUR)


def test_the_smallest_limits_in_order_pass() -> None:
    check_task_time_limits(soft=1, hard=2, visibility_timeout=3)
    with pytest.raises(ImproperlyConfigured, match="CELERY_TASK_TIME_LIMIT"):
        check_task_time_limits(soft=0, hard=2, visibility_timeout=3)


def test_a_time_limit_from_the_environment_is_checked_at_import() -> None:
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_settings(
            "config.settings.base",
            "CELERY_TASK_TIME_LIMIT",
            env={"CELERY_TASK_TIME_LIMIT": "7200"},
        )

    assert "ImproperlyConfigured" in excinfo.value.stderr
    assert "CELERY_TASK_TIME_LIMIT" in excinfo.value.stderr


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
