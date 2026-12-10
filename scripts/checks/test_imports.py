"""Only tests/ninja/ imports Django Ninja, no test module imports another, and
tests use the project's public names only."""

from __future__ import annotations

import ast
from itertools import pairwise
from typing import TYPE_CHECKING

from scripts.checks import BASE_DIR

if TYPE_CHECKING:
    from pathlib import Path

RULE = "docs/development.md#test-layout"
PROJECT_PACKAGES = {"apps", "config", "core", "scripts"}


def _imported(source: str) -> list[tuple[int, str]]:
    # `from a import b` gives `a` and `a.b`: `b` may be a module.
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found += [(node.lineno, alias.name) for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            module = "." * node.level + (node.module or "")
            dot = "" if module.endswith(".") else "."
            found.append((node.lineno, module))
            found += [(node.lineno, f"{module}{dot}{a.name}") for a in node.names]
    return found


def _in_ninja(path: Path) -> bool:
    return ("tests", "ninja") in pairwise(path.relative_to(BASE_DIR).parts)


def problems() -> list[str]:
    tree = sorted(
        path
        for path in [
            *BASE_DIR.glob("apps/*/tests/**/*.py"),
            *(BASE_DIR / "core" / "tests").rglob("*.py"),
            BASE_DIR / "conftest.py",
        ]
        if path.is_file()
    )
    found = []
    for path in tree:
        name = path.relative_to(BASE_DIR).as_posix()
        for line, imported in _imported(path.read_text(encoding="utf-8")):
            parts = imported.lstrip(".").split(".")
            if (
                path == BASE_DIR / "conftest.py"
                and not imported.startswith(".")
                and parts[0] == "ninja"
            ):
                found.append(f"{name}:{line}: the root conftest imports ninja")
            if not _in_ninja(path) and ("tests", "ninja") in pairwise(parts):
                found.append(f"{name}:{line}: imports tests/ninja/ from outside it")
            if any(part.startswith("test_") for part in parts):
                found.append(f"{name}:{line}: imports a test module")
            if (
                parts[0] in PROJECT_PACKAGES
                and "tests" not in parts
                and parts[-1].startswith("_")
                and not parts[-1].startswith("__")
            ):
                found.append(
                    f"{name}:{line}: imports the private {imported}: test it "
                    "through a public name"
                )
    return sorted(set(found))
