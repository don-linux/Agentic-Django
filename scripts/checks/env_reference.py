"""docs/environment/ lists every variable the examples hold and the code reads."""

from __future__ import annotations

import ast
import re
from typing import TYPE_CHECKING

from pydantic_settings import BaseSettings

from config.settings import env as env_classes
from scripts.checks import BASE_DIR

if TYPE_CHECKING:
    from pathlib import Path

DOCS = BASE_DIR / "docs/environment"
# A key line in an example, set or commented out: KEY=value or # KEY=value.
EXAMPLE_KEY = re.compile(r"^(?:# ?)?([A-Z][A-Z0-9_]*)=", re.MULTILINE)
TABLE_NAME = re.compile(r"^\| `([A-Z][A-Z0-9_]*)` \|", re.MULTILINE)
COMPOSE_VARIABLE = re.compile(r"(?<!\$)\$\{([A-Z][A-Z0-9_]*)")
SHELL_VARIABLE = re.compile(r"\$\{?([A-Z][A-Z0-9_]*)")
ENV_READERS = ("os.environ.get", "os.getenv", "os.environ.setdefault", "_int_env")
SETTINGS = BASE_DIR / "config/settings"


def _example_keys(path: str) -> set[str]:
    return set(EXAMPLE_KEY.findall((BASE_DIR / path).read_text()))


def _section_names(doc: str, heading: str) -> set[str]:
    # The table rows under a "## " heading, up to the next one; "### " subsections
    # belong to it.
    text = (DOCS / doc).read_text()
    start = text.index(f"\n## {heading}\n")
    end = text.find("\n## ", start + 1)
    return set(TABLE_NAME.findall(text[start : end if end != -1 else None]))


def _documented() -> set[str]:
    names: set[str] = set()
    for doc in ("development.md", "production.md"):
        names |= set(TABLE_NAME.findall((DOCS / doc).read_text()))
    return names


def _environment_reads(path: Path) -> set[str]:
    """The variable names `path` reads straight from os.environ."""
    names: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Subscript) and ast.unparse(node.value) == "os.environ":
            key = node.slice
        elif isinstance(node, ast.Call) and node.args:
            if ast.unparse(node.func) not in ENV_READERS:
                continue
            key = node.args[0]
        else:
            continue
        if isinstance(key, ast.Constant) and isinstance(key.value, str):
            names.add(key.value)
    return {name for name in names if name.isupper()}


def _read_by_settings() -> set[str]:
    """The fields of the settings classes: each is named after its variable."""
    names: set[str] = set()
    for value in vars(env_classes).values():
        if isinstance(value, type) and issubclass(value, BaseSettings):
            names |= set(value.model_fields)
    return names


def _read_by_python() -> set[str]:
    names = _read_by_settings()
    paths = [BASE_DIR / "manage.py", BASE_DIR / "docker/prod/gunicorn.conf.py"]
    for folder in ("config", "core", "apps", "scripts"):
        paths += (BASE_DIR / folder).rglob("*.py")
    for path in paths:
        if "tests" in path.parts or "migrations" in path.parts:
            continue
        names |= _environment_reads(path)
    return names


def _read_by_compose_and_scripts() -> set[str]:
    names: set[str] = set()
    for path in ("docker/dev/compose.yaml", "docker/prod/compose.yaml"):
        names |= set(COMPOSE_VARIABLE.findall((BASE_DIR / path).read_text()))
    for script in (BASE_DIR / "docker/prod").glob("*.sh"):
        names |= set(SHELL_VARIABLE.findall(script.read_text()))
    return names


RULE = "docs/environment/: every variable the examples hold and the stack reads"
EXAMPLES = (
    ("development.md", "Root `.env`", ".env.example"),
    ("development.md", "`docker/dev/.env`", "docker/dev/.env.example"),
    ("production.md", "`docker/prod/.env`", "docker/prod/.env.example"),
)
# The scan must see the code, or the check proves nothing.
MUST_READ = frozenset(
    {"DJANGO_SECRET_KEY", "DJANGO_ENV_FILE", "DJANGO_SECRETS_DIR", "HOST_UID"}
)


def problems() -> list[str]:
    found = []
    for doc, heading, example in EXAMPLES:
        documented = _section_names(doc, heading)
        keys = _example_keys(example)
        found += [
            f"{example}: {key} missing from {doc}" for key in sorted(keys - documented)
        ]
        found += [
            f"{doc} {heading}: {key} not in {example}"
            for key in sorted(documented - keys)
        ]
    read = _read_by_python() | _read_by_compose_and_scripts()
    found += [f"the scan no longer sees {name}" for name in sorted(MUST_READ - read)]
    found += [
        f"{name} is read but not documented" for name in sorted(read - _documented())
    ]
    # A variable is a typed field in config/settings/env.py. Two say where the
    # others come from, so they are read directly: DJANGO_ENV_FILE, the .env
    # _env_file.py loads, and DJANGO_SECRETS_DIR, the secret files env.py reads.
    reads = {
        path.name: _environment_reads(path)
        for path in SETTINGS.glob("*.py")
        if _environment_reads(path)
    }
    if reads != {
        "_env_file.py": {"DJANGO_ENV_FILE"},
        "env.py": {"DJANGO_SECRETS_DIR"},
    }:
        found.append(f"settings read the environment outside env.py: {reads}")
    return found
