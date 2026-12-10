"""Production serves the staff schema and no Swagger UI page
(docs/DECISIONS.md#api-contract)."""

from __future__ import annotations

from core.tests.production_settings import run_python

# A fresh interpreter: the URLconf, and the NinjaAPI it mounts, are built once
# per process from the settings it starts with.
_ROUTES = """
import django

django.setup()

from django.urls import NoReverseMatch, reverse

print(reverse("api:openapi-json"))
try:
    print(reverse("api:openapi-view"))
except NoReverseMatch:
    print("no-docs-page")
"""


def test_production_mounts_the_schema_but_no_swagger_page() -> None:
    result = run_python(
        _ROUTES, env={"DJANGO_SETTINGS_MODULE": "config.settings.production"}
    )

    assert result.stdout.split() == ["/api/v1/schema/", "no-docs-page"]


def test_the_test_settings_mount_both() -> None:
    # The same script, so the production result is the setting, not the script.
    result = run_python(_ROUTES, env={"DJANGO_SETTINGS_MODULE": "config.settings.test"})

    assert result.stdout.split() == ["/api/v1/schema/", "/api/v1/docs/"]
