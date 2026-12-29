"""Production serves no schema and no Swagger UI (docs/DECISIONS.md#api-contract)."""

from __future__ import annotations

import pytest

from core.tests.production_settings import run_python

# A fresh interpreter: the URLconf, and the NinjaAPI it mounts, are built once
# per process from the settings it starts with.
_ROUTES = """
import django

django.setup()

from config.api import api

print(*(route.name for route in api.urls[0] if route.name.startswith("openapi")))
"""


@pytest.mark.parametrize(
    ("module", "routes"),
    [("production", []), ("test", ["openapi-json", "openapi-view"])],
)
def test_only_development_mounts_the_schema_and_the_docs(
    module: str, routes: list[str]
) -> None:
    result = run_python(
        _ROUTES, env={"DJANGO_SETTINGS_MODULE": f"config.settings.{module}"}
    )

    assert result.stdout.split() == routes
