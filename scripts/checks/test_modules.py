"""Every test module holds a test, and no support module holds one pytest never runs."""

from __future__ import annotations

import ast
from typing import TYPE_CHECKING

from scripts.checks import BASE_DIR

if TYPE_CHECKING:
    from pathlib import Path

RULE = "docs/development.md#test-layout"


def _is_test_module(path: Path) -> bool:
    # [tool.pytest] python_files in pyproject.toml.
    return path.name == "tests.py" or path.name.startswith("test_")


def _tests(source: str) -> list[ast.stmt]:
    # What pytest collects: top-level test_* functions and Test* classes.
    return [
        node
        for node in ast.parse(source).body
        if (
            isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            and node.name.startswith("test")
        )
        or (isinstance(node, ast.ClassDef) and node.name.startswith("Test"))
    ]


def problems() -> list[str]:
    found = []
    for path in sorted(
        [
            *BASE_DIR.glob("apps/*/tests/**/*.py"),
            *(BASE_DIR / "core").rglob("tests/**/*.py"),
        ]
    ):
        name = path.relative_to(BASE_DIR).as_posix()
        tests = _tests(path.read_text(encoding="utf-8"))
        if _is_test_module(path) and not tests:
            found.append(f"{name}: a test module without a test: delete it")
        elif not _is_test_module(path) and tests:
            found += [
                f"{name}:{node.lineno}: a test in a support module, which pytest "
                "never collects"
                for node in tests
            ]
    return found
