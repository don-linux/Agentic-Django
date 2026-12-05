"""API routes are kebab-case and end in a slash."""

from __future__ import annotations

import re
from importlib import import_module

from django.conf import settings
from django.urls import URLPattern
from django.urls import URLResolver

RULE = "docs/api.md#paths: kebab-case with a trailing slash"
PATH_PARAMETER = re.compile(r"\(\?P<\w+>[^)]*\)|<(?:\w+:)?\w+>")
STATIC_SEGMENT = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


def _routes(patterns: list[URLPattern | URLResolver], prefix: str = "") -> list[str]:
    routes = []
    for pattern in patterns:
        route = prefix + str(pattern.pattern).removeprefix("^").removesuffix("$")
        if isinstance(pattern, URLResolver):
            routes += _routes(pattern.url_patterns, route)
        else:
            routes.append(route)
    return routes


def problems() -> list[str]:
    urlpatterns: list[URLPattern | URLResolver] = import_module(
        settings.ROOT_URLCONF
    ).urlpatterns
    api = [route for route in _routes(urlpatterns) if route.startswith("api/")]
    found = (
        []
        if any(r.startswith("api/v1/users/") for r in api)
        else ["no api/v1/users/ route"]
    )
    for route in api:
        normalized = PATH_PARAMETER.sub("{param}", route)
        segments = [
            part for part in normalized.split("/") if part and part != "{param}"
        ]
        if not normalized.endswith("/") or not all(
            STATIC_SEGMENT.fullmatch(segment) for segment in segments
        ):
            found.append(f"{route} is not kebab-case with a trailing slash")
    return found
