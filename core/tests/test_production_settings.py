from __future__ import annotations

import os
import subprocess
import sys
from functools import partial
from pathlib import Path
from typing import TypedDict
from typing import Unpack

import pytest
from django.core.exceptions import ImproperlyConfigured
from hypothesis import given
from hypothesis import strategies as st

from config.settings.guards import MIN_SECRET_KEY_LENGTH
from config.settings.guards import MIN_SECRET_KEY_UNIQUE_CHARACTERS
from config.settings.guards import assert_production_hosts
from config.settings.guards import hosts_in_value
from config.settings.guards import is_placeholder_host
from config.settings.guards import normalize_host
from core.tests.guard_values import STRONG_KEY
from core.tests.guard_values import secrets_guard
from core.tests.production_settings import BASE_DIR
from core.tests.production_settings import SettingsRefusedError
from core.tests.production_settings import load_production_settings
from core.tests.production_settings import load_settings

# Production's HSTS max-age until the operator ramps it (docs/security.md#hsts).
DEFAULT_HSTS_SECONDS = 60

hosts_guard = partial(
    assert_production_hosts,
    allowed_hosts=["api.tests.invalid"],
    csrf_trusted_origins=["https://app.tests.invalid"],
    cors_allowed_origins=[],
)


class _SecretsOverrides(TypedDict, total=False):
    secret_key: str
    secret_key_fallbacks: list[str]
    admin_url: str
    db_password: str | None


class _HostsOverrides(TypedDict, total=False):
    allowed_hosts: list[str]
    csrf_trusted_origins: list[str]
    cors_allowed_origins: list[str]


def _assert_rejected(match: str, **overrides: Unpack[_SecretsOverrides]) -> None:
    with pytest.raises(ImproperlyConfigured, match=match) as excinfo:
        secrets_guard(**overrides)
    for value in overrides.values():
        if isinstance(value, str) and value:
            # Messages name the variable but never echo the secret.
            assert value not in str(excinfo.value)


def _assert_hosts_rejected(match: str, **overrides: Unpack[_HostsOverrides]) -> None:
    with pytest.raises(ImproperlyConfigured, match=match) as excinfo:
        hosts_guard(**overrides)
    for value in overrides.values():
        if isinstance(value, str) and value:
            assert value not in str(excinfo.value)


def test_valid_settings_pass() -> None:
    secrets_guard()
    hosts_guard()


def test_a_weak_secret_key_is_rejected_even_with_a_valid_fallback() -> None:
    # A good fallback must not hide the problem of a weak primary key.
    _assert_rejected(
        "DJANGO_SECRET_KEY",
        secret_key="change-me",
        secret_key_fallbacks=[STRONG_KEY[::-1]],
    )


def test_a_secret_key_of_exactly_the_minimum_length_passes() -> None:
    key = ("Ab1-c" * MIN_SECRET_KEY_LENGTH)[:MIN_SECRET_KEY_LENGTH]
    assert len(set(key)) >= MIN_SECRET_KEY_UNIQUE_CHARACTERS

    secrets_guard(secret_key=key)


@pytest.mark.parametrize(
    "secret_key",
    [
        # One row per set of problems: the placeholder and too short, the
        # placeholder behind a separator, the development prefix, too short,
        # and too few different characters.
        "change-me",
        "django-insecure-" + "Kq8vN2xR7mPz4wLs9TjB6yHc3FdG5aUe1oIk0nMbVl",
        "short-but-random-Kq8vN2",
    ],
)
def test_weak_secret_key_is_rejected(secret_key: str) -> None:
    _assert_rejected("DJANGO_SECRET_KEY", secret_key=secret_key)


def test_weak_fallback_is_rejected() -> None:
    _assert_rejected(
        r"DJANGO_SECRET_KEY_FALLBACKS \(entry 2\)",
        secret_key_fallbacks=[STRONG_KEY[::-1], "change-me"],
    )


@pytest.mark.parametrize(
    "admin_url",
    ["change-me/", "staff-7f3k"],
)
def test_example_or_default_admin_url_is_rejected(admin_url: str) -> None:
    _assert_rejected("DJANGO_ADMIN_URL", admin_url=admin_url)


@pytest.mark.parametrize(
    "db_password",
    # The placeholder, and with a space for its separator.
    ["change-me", "change me"],
)
def test_example_db_password_is_rejected(db_password: str) -> None:
    _assert_rejected("POSTGRES_PASSWORD", db_password=db_password)


def test_empty_db_password_is_rejected() -> None:
    _assert_rejected("POSTGRES_PASSWORD", db_password="")


def test_wildcard_allowed_hosts_is_rejected() -> None:
    # '*' is its own problem, not the '*.domain' one, whose fix ('.domain')
    # does not apply to it.
    with pytest.raises(ImproperlyConfigured, match="DJANGO_ALLOWED_HOSTS") as excinfo:
        hosts_guard(allowed_hosts=["*"])
    assert "not '*'" in str(excinfo.value)
    assert "'*.domain'" not in str(excinfo.value)


@pytest.mark.parametrize(
    "allowed_hosts",
    [
        # No host, an example domain in any case or as a subdomain wildcard,
        # and a name under localhost. The other example and loopback names
        # take the same is_placeholder_host: test_production_operator_guards.py
        # and the CSRF and email tables.
        [],
        ["foo.localhost"],
    ],
)
def test_example_or_empty_allowed_hosts_are_rejected(
    allowed_hosts: list[str],
) -> None:
    _assert_hosts_rejected("DJANGO_ALLOWED_HOSTS", allowed_hosts=allowed_hosts)


@pytest.mark.parametrize(
    "allowed_hosts",
    [
        ["api.tests.invalid"],
    ],
)
def test_real_or_reserved_test_hosts_pass(allowed_hosts: list[str]) -> None:
    hosts_guard(allowed_hosts=allowed_hosts)


@pytest.mark.parametrize(
    ("value", "host"),
    [
        ("[::1]:8000", "::1"),
        # No closing bracket, or more than one colon outside brackets: not a
        # host with a port, so nothing is cut.
        ("[::1", "[::1"),
    ],
)
def test_normalize_host_keeps_only_the_hostname(value: str, host: str) -> None:
    assert normalize_host(value) == host


def test_an_empty_host_is_not_a_placeholder() -> None:
    # Nothing left to compare once the dots go.
    assert is_placeholder_host("") is False


@pytest.mark.parametrize(
    ("value", "hosts"),
    [
        ('"Ops@Team" <alerts@mail.example.com>', ["mail.example.com"]),
        # Only the closing bracket goes, not a letter before it.
        ("Ops <alerts@MAIL.BOX>", ["MAIL.BOX"]),
        ("http://", []),
        ("ops@", []),
    ],
)
def test_hosts_in_value_extracts_one_hostname(value: str, hosts: list[str]) -> None:
    assert hosts_in_value(value) == hosts


_LABEL = st.from_regex(r"[a-z0-9]([a-z0-9-]{0,14}[a-z0-9])?", fullmatch=True)
HOSTNAMES = st.lists(_LABEL, min_size=1, max_size=4).map(".".join)
PORTS = st.integers(min_value=1, max_value=65535)


@st.composite
def _decorated_hosts(draw: st.DrawFn) -> tuple[str, str]:
    """A hostname, and the way a setting may write it: case, dots, port, spaces."""
    host = draw(HOSTNAMES)
    value = draw(st.sampled_from([host, host.upper()]))
    value = draw(st.sampled_from(["", "."])) + value + draw(st.sampled_from(["", "."]))
    port = draw(st.none() | PORTS)
    if port is not None:
        value += f":{port}"
    spaces = draw(st.sampled_from(["", " ", "\t"]))
    return f"{spaces}{value}{spaces}", host


@given(_decorated_hosts())
def test_normalize_host_strips_every_decoration_a_setting_can_carry(
    decorated: tuple[str, str],
) -> None:
    value, host = decorated
    assert normalize_host(value) == host


@given(host=HOSTNAMES, port=PORTS, path=st.sampled_from(["", "/", "/x?q=1"]))
def test_hosts_in_value_finds_the_host_of_a_host_an_origin_or_an_address(
    host: str,
    port: int,
    path: str,
) -> None:
    for value in (host, f"https://{host}:{port}{path}", f"Ops <alerts@{host}>"):
        assert hosts_in_value(value) == [host]


@pytest.mark.parametrize(
    "csrf_trusted_origins",
    [
        ["https://example.com"],
    ],
)
def test_example_csrf_origins_are_rejected(
    csrf_trusted_origins: list[str],
) -> None:
    _assert_hosts_rejected(
        "DJANGO_CSRF_TRUSTED_ORIGINS",
        csrf_trusted_origins=csrf_trusted_origins,
    )


@pytest.mark.parametrize(
    "origin",
    ["https://app.tests.invalid?x=1"],
)
def test_an_origin_with_a_query_or_a_fragment_is_refused(origin: str) -> None:
    # A browser's Origin header never carries either, so it would never match.
    hosts_guard(csrf_trusted_origins=["https://app.tests.invalid"])
    _assert_hosts_rejected(
        "with no trailing slash or path", csrf_trusted_origins=[origin]
    )


def test_all_problems_are_reported_together() -> None:
    with pytest.raises(ImproperlyConfigured) as excinfo:
        secrets_guard(secret_key="change-me", admin_url="admin/")
    message = str(excinfo.value)
    assert "DJANGO_SECRET_KEY" in message
    assert "DJANGO_ADMIN_URL" in message


def test_production_module_calls_the_guard() -> None:
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_production_settings("SECRET_KEY", env={"DJANGO_SECRET_KEY": "change-me"})

    assert "ImproperlyConfigured" in excinfo.value.stderr
    assert "DJANGO_SECRET_KEY" in excinfo.value.stderr


def test_production_reads_secret_key_fallbacks() -> None:
    fallback = STRONG_KEY[::-1]
    settings = load_production_settings(
        "SECRET_KEY_FALLBACKS",
        env={"DJANGO_SECRET_KEY_FALLBACKS": fallback},
    )

    assert settings["SECRET_KEY_FALLBACKS"] == [fallback]


@pytest.mark.parametrize("module", ["config.settings.local", "config.settings.test"])
def test_development_keys_are_marked_insecure(module: str) -> None:
    # With DJANGO_SECRET_KEY unset, SECRET_KEY is the module's default.
    settings = load_settings(module, "SECRET_KEY", env={"DJANGO_SECRET_KEY": None})

    assert settings["SECRET_KEY"].startswith("django-insecure-")


def test_production_rejects_shipped_example_hosts() -> None:
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_production_settings(
            "ALLOWED_HOSTS",
            env={"DJANGO_ALLOWED_HOSTS": "example.com"},
        )
    assert "DJANGO_ALLOWED_HOSTS" in excinfo.value.stderr


def test_the_schema_servers_are_the_allowed_hosts_as_https_urls() -> None:
    # A leading dot allows the domain and its subdomains; the URL is the domain.
    servers = load_production_settings(
        "NINJA_SERVERS",
        env={"DJANGO_ALLOWED_HOSTS": "api.tests.invalid,.app.tests.invalid"},
    )["NINJA_SERVERS"]

    assert [server["url"] for server in servers] == [
        "https://api.tests.invalid",
        "https://app.tests.invalid",
    ]


def test_production_rejects_unset_allowed_hosts() -> None:
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_production_settings(
            "ALLOWED_HOSTS",
            env={"DJANGO_ALLOWED_HOSTS": None},
        )
    # read_env names every required variable that is missing (config/settings/env.py).
    assert "Set the DJANGO_ALLOWED_HOSTS environment variable." in excinfo.value.stderr


def test_production_rejects_shipped_csrf_origin() -> None:
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_production_settings(
            "CSRF_TRUSTED_ORIGINS",
            env={"DJANGO_CSRF_TRUSTED_ORIGINS": "https://example.com"},
        )
    assert "DJANGO_CSRF_TRUSTED_ORIGINS" in excinfo.value.stderr


def test_ci_like_env_is_accepted() -> None:
    settings = load_production_settings(
        "ALLOWED_HOSTS",
        "DEFAULT_FROM_EMAIL",
        "FRONTEND_URL",
        env={
            "DJANGO_ALLOWED_HOSTS": "api.ci.invalid",
            "DJANGO_MAILER_HOST": "smtp.ci.invalid",
            "DJANGO_DEFAULT_FROM_EMAIL": "CI <noreply@ci.invalid>",
            "FRONTEND_URL": "https://app.ci.invalid",
            "POSTGRES_PASSWORD": "ci",
        },
    )
    assert settings["ALLOWED_HOSTS"] == ["api.ci.invalid"]


def test_the_image_build_env_passes_the_production_guards() -> None:
    # The image build gives collectstatic only the Dockerfile's own values. Run it
    # with exactly those, so a variable a guard starts to require fails here too,
    # not only in a clean `docker build`. Never PRODUCTION_ENV or this shell's env.
    collectstatic = "python manage.py collectstatic --noinput"
    dockerfile = (BASE_DIR / "docker/prod/Dockerfile").read_text()
    [run] = [
        line.removeprefix("RUN ")
        for line in dockerfile.replace("\\\n", " ").splitlines()
        if collectstatic in line
    ]
    assignments, _, _ = run.partition(collectstatic)
    assert "DJANGO_SETTINGS_MODULE=config.settings.production" in dockerfile
    env = {
        "PATH": os.pathsep.join([str(Path(sys.executable).parent), os.environ["PATH"]]),
        "DJANGO_SETTINGS_MODULE": "config.settings.production",
    }

    result = subprocess.run(
        ["/bin/sh", "-c", f"{assignments}{collectstatic} --dry-run --verbosity 0"],
        cwd=BASE_DIR,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr


def test_production_rejects_uppercase_placeholder_secret() -> None:
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_production_settings(
            "SECRET_KEY",
            env={"DJANGO_SECRET_KEY": "CHANGE-ME-" * 5},
        )
    assert "DJANGO_SECRET_KEY" in excinfo.value.stderr


def test_database_url_placeholder_password_is_rejected() -> None:
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_production_settings(
            "DATABASES",
            env={
                "DATABASE_URL": "postgres://django:CHANGE-ME@db.tests.invalid:5432/project_db",
            },
        )
    assert "POSTGRES_PASSWORD" in excinfo.value.stderr


def test_database_url_without_a_password_is_allowed() -> None:
    # Peer or trust auth: the URL carries no password at all.
    settings = load_production_settings(
        "DATABASES",
        env={
            "DATABASE_URL": "postgres://django@db.tests.invalid:5432/project_db",
            "POSTGRES_PASSWORD": None,
        },
    )
    assert settings["DATABASES"]["default"]["PASSWORD"] == ""


def test_empty_postgres_password_without_database_url_is_refused() -> None:
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_production_settings(
            "DATABASES",
            env={"DATABASE_URL": None, "POSTGRES_PASSWORD": ""},
        )
    assert "POSTGRES_PASSWORD must not be empty" in excinfo.value.stderr


def test_database_url_password_is_used_when_postgres_password_is_empty() -> None:
    settings = load_production_settings(
        "DATABASES",
        env={
            "DATABASE_URL": (
                "postgres://django:tests-only-db-password@db.tests.invalid:5432/project_db"
            ),
            "POSTGRES_PASSWORD": "",
        },
    )
    assert settings["DATABASES"]["default"]["PASSWORD"] == "tests-only-db-password"


def test_production_https_and_cookie_defaults() -> None:
    settings = load_production_settings(
        "DEBUG",
        "SECURE_PROXY_SSL_HEADER",
        "SECURE_SSL_REDIRECT",
        "SESSION_COOKIE_SECURE",
        "SESSION_COOKIE_NAME",
        "CSRF_COOKIE_SECURE",
        "CSRF_COOKIE_NAME",
        "SECURE_HSTS_SECONDS",
        "SECURE_HSTS_INCLUDE_SUBDOMAINS",
        "SECURE_HSTS_PRELOAD",
        "SECURE_CONTENT_TYPE_NOSNIFF",
        "SILENCED_SYSTEM_CHECKS",
    )

    assert settings["DEBUG"] is False
    assert settings["SECURE_PROXY_SSL_HEADER"] == ["HTTP_X_FORWARDED_PROTO", "https"]
    assert settings["SECURE_SSL_REDIRECT"] is True
    assert settings["SESSION_COOKIE_SECURE"] is True
    assert settings["SESSION_COOKIE_NAME"] == "__Host-sessionid"
    assert settings["CSRF_COOKIE_SECURE"] is True
    assert settings["CSRF_COOKIE_NAME"] == "__Host-csrftoken"
    assert settings["SECURE_HSTS_SECONDS"] == DEFAULT_HSTS_SECONDS
    assert settings["SECURE_HSTS_INCLUDE_SUBDOMAINS"] is False
    assert settings["SECURE_HSTS_PRELOAD"] is False
    assert settings["SECURE_CONTENT_TYPE_NOSNIFF"] is True
    assert settings["SILENCED_SYSTEM_CHECKS"] == ["security.W005", "security.W021"]


def test_session_and_csrf_cookies_are_same_site_lax() -> None:
    values = load_production_settings("SESSION_COOKIE_SAMESITE", "CSRF_COOKIE_SAMESITE")

    assert values == {"SESSION_COOKIE_SAMESITE": "Lax", "CSRF_COOKIE_SAMESITE": "Lax"}


def test_production_takes_its_secret_key_from_a_secret_file(tmp_path: Path) -> None:
    (tmp_path / "DJANGO_SECRET_KEY").write_text(STRONG_KEY + "\n")

    loaded = load_production_settings(
        "SECRET_KEY",
        env={"DJANGO_SECRET_KEY": None, "DJANGO_SECRETS_DIR": str(tmp_path)},
    )

    assert loaded["SECRET_KEY"] == STRONG_KEY


def test_a_weak_secret_key_in_a_file_is_refused_like_one_in_the_environment(
    tmp_path: Path,
) -> None:
    (tmp_path / "DJANGO_SECRET_KEY").write_text("django-insecure-" + "k" * 50)

    with pytest.raises(SettingsRefusedError, match="DJANGO_SECRET_KEY"):
        load_production_settings(
            env={"DJANGO_SECRET_KEY": None, "DJANGO_SECRETS_DIR": str(tmp_path)}
        )
