"""The rules of this repository that no linter knows. See docs/development.md."""

from __future__ import annotations

import ast
import re
from typing import TYPE_CHECKING

import pytest
from django.apps import apps
from django.conf import settings
from django.db import models

from config.api import api

if TYPE_CHECKING:
    from pathlib import Path

# "<app_label>.<Model>.<field>": the child belongs to its parent and goes with it.
CASCADE_ALLOWED: set[str] = set()
# Inline suppressions by file. A new one is added here with its reason in
# docs/typing.md#permanent, once the cause cannot be fixed.
SUPPRESSIONS_ALLOWED = {
    "config/settings/local.py": 2,
    "config/settings/production.py": 1,
    "config/settings/test.py": 1,
    "docker/prod/gunicorn.conf.py": 2,
}
SUPPRESSION = re.compile(
    r"#\s*(ruff:|mypy:|(ruff:\s*)?noqa|type:\s*ignore|pragma:)"
    r"|\bpytest\.(mark\.)?(skip|skipif|xfail|importorskip|filterwarnings)\b"
    r"|\bno_type_check\b"
    r"|\b(unittest|case)(\.| import )(skip\w*|SkipTest|expectedFailure)\b|\bskipTest\("
)
# FLUSHDB on Valkey, rate limits included, under any name a cache is given.
CACHE_CLEAR = re.compile(r"cache(s\[[^\]]*\])?\.clear\(")
HTTP_IMPORT = re.compile(r"^\s*(from|import) django\.http\b", re.MULTILINE)
API_PATH = re.compile(r"(/([a-z0-9]+(-[a-z0-9]+)*|\{\w+\}))+/")


def _python_files() -> list[Path]:
    folders = ("apps", "config", "core", "docker/prod", "scripts")
    return [
        *settings.BASE_DIR.glob("*.py"),
        *(
            path
            for name in folders
            for path in (settings.BASE_DIR / name).rglob("*.py")
        ),
    ]


def _name(path: Path) -> str:
    return path.relative_to(settings.BASE_DIR).as_posix()


def test_a_foreign_key_cascades_only_to_an_owned_child() -> None:
    cascades = {
        f"{model._meta.label}.{field.name}"
        for model in apps.get_models()
        if model.__module__.startswith(("apps.", "core."))
        for field in model._meta.get_fields()
        if isinstance(field, models.ForeignKey)
        and field.remote_field.on_delete in {models.CASCADE, models.DB_CASCADE}
    }

    assert cascades == CASCADE_ALLOWED


def test_services_and_selectors_take_keyword_only_arguments() -> None:
    layers = [
        path
        for path in (settings.BASE_DIR / "apps").glob("*/**/*.py")
        if {path.stem, path.parent.name} & {"services", "selectors"}
        and "tests" not in path.parts
    ]
    positional = [
        f"{_name(path)}: {node.name}"
        for path in layers
        for node in ast.parse(path.read_text()).body
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef)
        and not node.name.startswith("_")
        and (node.args.posonlyargs or node.args.args or node.args.vararg)
    ]

    assert layers
    assert positional == []
    # They know nothing of HTTP. import-linter keeps Ninja out.
    assert [
        _name(path) for path in layers if HTTP_IMPORT.search(path.read_text())
    ] == []


@pytest.mark.parametrize("path", api.get_openapi_schema()["paths"])
def test_an_api_path_is_kebab_case_with_a_trailing_slash(path: str) -> None:
    assert API_PATH.fullmatch(path)


def test_a_header_of_the_api_has_no_underscore() -> None:
    # Gunicorn drops one silently, and Ninja names a parameter without an alias so.
    names = [
        parameter["name"]
        for path in api.get_openapi_schema()["paths"].values()
        for operation in path.values()
        for parameter in operation.get("parameters", [])
        if parameter["in"] == "header"
    ]

    assert [name for name in names if "_" in name] == []


def test_no_new_suppression() -> None:
    found = {
        _name(path): count
        for path in _python_files()
        if path.name != "test_conventions.py"
        and (count := len(SUPPRESSION.findall(path.read_text())))
    }

    assert found == SUPPRESSIONS_ALLOWED


def test_only_conftest_clears_a_cache() -> None:
    clearing = [
        _name(path)
        for path in _python_files()
        if path.name != "conftest.py" and CACHE_CLEAR.search(path.read_text())
    ]

    assert clearing == []


def test_only_the_settings_read_the_environment() -> None:
    readers = {
        _name(path)
        for path in _python_files()
        if not {"tests", "conftest.py"} & {*path.parts}
        and re.search(r"\bos\.environ\b|\bgetenv\b|from os import", path.read_text())
    }

    assert readers == {
        # DJANGO_SETTINGS_MODULE.
        "manage.py",
        "config/celery.py",
        "config/wsgi.py",
        # The .env file, and the typed fields.
        "config/settings/_env_file.py",
        "config/settings/env.py",
        # Gunicorn loads before Django.
        "docker/prod/gunicorn.conf.py",
    }
