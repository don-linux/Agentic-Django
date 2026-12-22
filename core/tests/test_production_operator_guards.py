from __future__ import annotations

from typing import Any

import pytest
from django.core.exceptions import ImproperlyConfigured

from config.settings.guards import assert_production_hosts
from config.settings.guards import assert_production_hsts
from core.tests.guard_values import email_guard
from core.tests.guard_values import secrets_guard
from core.tests.guard_values import smtp_mailers
from core.tests.production_settings import SettingsRefusedError
from core.tests.production_settings import load_production_settings


@pytest.mark.parametrize("admin_url", ["api/", "api/v1/"])
def test_an_admin_url_under_an_app_route_is_rejected(admin_url: str) -> None:
    with pytest.raises(ImproperlyConfigured, match="DJANGO_ADMIN_URL"):
        secrets_guard(admin_url=admin_url)


def test_an_admin_url_beside_the_app_routes_is_accepted() -> None:
    admin_url = "staff-7f3k/"

    secrets_guard(admin_url=admin_url)


@pytest.mark.parametrize("admin_url", ["/admin/", "/api/staff/"])
def test_an_admin_url_with_a_leading_slash_is_rejected(admin_url: str) -> None:
    with pytest.raises(ImproperlyConfigured, match="must not start with '/'"):
        secrets_guard(admin_url=admin_url)


def test_the_default_admin_url_is_rejected_whatever_the_case() -> None:
    with pytest.raises(ImproperlyConfigured, match="default admin path"):
        secrets_guard(admin_url="ADMIN/")


@pytest.mark.parametrize(
    ("admin_url", "problem"),
    [
        ("staff 7f3k/", "must not contain whitespace"),
        ("staff-7f3k/?x=1", "must not contain '?'"),
        ("staff-7f3k/#x", "must not contain '#'"),
        ("staff/../x/", "must not contain '..'"),
    ],
)
def test_a_malformed_admin_url_is_rejected(admin_url: str, problem: str) -> None:
    with pytest.raises(ImproperlyConfigured, match=problem):
        secrets_guard(admin_url=admin_url)


def test_example_and_empty_and_star_hosts_are_rejected() -> None:
    for hosts in (
        [],
        ["example.com"],
        ["example.org"],
        ["api.example.net"],
        ["localhost"],
        ["*.tests.invalid"],
    ):
        with pytest.raises(ImproperlyConfigured, match="DJANGO_ALLOWED_HOSTS"):
            assert_production_hosts(
                allowed_hosts=hosts, csrf_trusted_origins=[], cors_allowed_origins=[]
            )
    assert_production_hosts(
        allowed_hosts=[".tests.invalid"],
        csrf_trusted_origins=[],
        cors_allowed_origins=[],
    )


def test_empty_from_and_example_org_and_http_frontend_are_rejected() -> None:
    with pytest.raises(ImproperlyConfigured, match="DJANGO_DEFAULT_FROM_EMAIL"):
        email_guard(default_from_email="")
    with pytest.raises(ImproperlyConfigured, match="DJANGO_DEFAULT_FROM_EMAIL"):
        email_guard(default_from_email="Ops <noreply@example.org>")
    with pytest.raises(ImproperlyConfigured, match="FRONTEND_URL"):
        email_guard(frontend_url="http://app.tests.invalid")
    with pytest.raises(ImproperlyConfigured, match="DJANGO_MAILER_HOST"):
        email_guard(mailers=smtp_mailers(host="smtp.example.org"))


def test_cors_origins_with_slash_http_example_or_localhost_are_rejected() -> None:
    hosts = ["api.tests.invalid"]
    assert_production_hosts(
        allowed_hosts=hosts,
        csrf_trusted_origins=[],
        cors_allowed_origins=["https://app.tests.invalid"],
    )
    assert_production_hosts(
        allowed_hosts=hosts, csrf_trusted_origins=[], cors_allowed_origins=[]
    )
    for origin in (
        "https://app.tests.invalid/",
        "http://app.tests.invalid",
        "https://app.example.com",
        "http://localhost:3000",
    ):
        with pytest.raises(ImproperlyConfigured, match="CORS_ALLOWED_ORIGINS"):
            assert_production_hosts(
                allowed_hosts=hosts,
                csrf_trusted_origins=[],
                cors_allowed_origins=[origin],
            )


def test_hsts_preload_or_zero_max_age_is_rejected() -> None:
    assert_production_hsts(seconds=60, include_subdomains=False, preload=False)
    assert_production_hsts(seconds=31_536_000, include_subdomains=True, preload=True)
    with pytest.raises(ImproperlyConfigured, match="DJANGO_SECURE_HSTS_SECONDS"):
        assert_production_hsts(seconds=0, include_subdomains=False, preload=False)
    with pytest.raises(ImproperlyConfigured, match="DJANGO_SECURE_HSTS"):
        assert_production_hsts(seconds=60, include_subdomains=True, preload=False)
    with pytest.raises(ImproperlyConfigured, match="DJANGO_SECURE_HSTS"):
        assert_production_hsts(seconds=60, include_subdomains=False, preload=True)


# production.py passes each setting to its guard; the guards' logic is tested
# as functions above. One row per value only the module's wiring can refuse:
# an empty host list, two values the error must not echo, and the CORS and HSTS
# kwargs.
@pytest.mark.parametrize(
    ("env", "variable"),
    [
        ({"DJANGO_ALLOWED_HOSTS": ""}, "DJANGO_ALLOWED_HOSTS"),
        ({"DJANGO_SECRET_KEY": ("CHANGE-ME-" * 6)[:55]}, "DJANGO_SECRET_KEY"),
        ({"DJANGO_ADMIN_URL": "Change-Me/"}, "DJANGO_ADMIN_URL"),
        (
            {"CORS_ALLOWED_ORIGINS": "https://app.example.com"},
            "CORS_ALLOWED_ORIGINS",
        ),
        ({"DJANGO_SECURE_HSTS_SECONDS": "0"}, "DJANGO_SECURE_HSTS_SECONDS"),
        (
            {"DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS": "true"},
            "DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS",
        ),
    ],
)
def test_production_module_refuses_operator_mistakes(
    env: dict[str, Any],
    variable: str,
) -> None:
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_production_settings("SECRET_KEY", env=env)
    assert "ImproperlyConfigured" in excinfo.value.stderr
    assert variable in excinfo.value.stderr
    for value in env.values():
        if isinstance(value, str) and ("CHANGE-ME" in value or "Change-Me" in value):
            assert value not in excinfo.value.stderr
