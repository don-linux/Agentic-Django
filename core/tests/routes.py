"""URL route helpers shared by the tests."""

from __future__ import annotations

from importlib import import_module

from django.conf import settings
from django.urls import URLPattern
from django.urls import URLResolver


def root_urlpatterns() -> list[URLPattern | URLResolver]:
    """The urlpatterns of ROOT_URLCONF, the list Django resolves every path with."""
    urlpatterns: list[URLPattern | URLResolver] = import_module(
        settings.ROOT_URLCONF
    ).urlpatterns
    return urlpatterns


def all_routes(patterns: list[URLPattern | URLResolver], prefix: str = "") -> list[str]:
    routes = []
    for pattern in patterns:
        route = prefix + str(pattern.pattern).removeprefix("^").removesuffix("$")
        if isinstance(pattern, URLResolver):
            routes += all_routes(pattern.url_patterns, route)
        else:
            routes.append(route)
    return routes
