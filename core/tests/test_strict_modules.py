"""
pyright checks every module of core/api in strict mode, or the module is a
documented exception.

A new core/api module that is not in [tool.pyright] strict would get standard
mode silently, and an Unknown type in it would go unnoticed. The two
exceptions each have their row in docs/typing.md#permanent.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
TYPING_DOC = BASE_DIR / "docs" / "typing.md"
AGENTS_DOC = BASE_DIR / "AGENTS.md"
# Standard mode: allauth ships no types, and Ninja types CursorPagination's
# queryset as a bare QuerySet.
STANDARD = {"core/api/auth.py", "core/api/cursor.py"}


def _strict() -> set[str]:
    config = tomllib.loads((BASE_DIR / "pyproject.toml").read_text())
    return set(config["tool"]["pyright"]["strict"])


def _core_api_modules() -> set[str]:
    return {
        path.relative_to(BASE_DIR).as_posix()
        for path in (BASE_DIR / "core" / "api").glob("*.py")
    }


def _permanent_rows() -> str:
    text = TYPING_DOC.read_text()
    return text.split("### Permanent", 1)[1].split("\n### ", 1)[0]


def test_every_core_api_module_is_strict_or_a_documented_exception() -> None:
    modules = _core_api_modules()

    assert modules >= STANDARD
    assert modules - _strict() == STANDARD


def test_the_exceptions_are_not_strict() -> None:
    assert not STANDARD & _strict()


def test_each_exception_has_a_permanent_row() -> None:
    rows = _permanent_rows()

    assert [module for module in sorted(STANDARD) if f"`{module}`" not in rows] == []


def test_a_module_missing_from_the_list_is_found() -> None:
    # The negative case: the same difference names a module left out.
    strict = _strict() - {"core/api/parsers.py"}

    assert _core_api_modules() - strict == {*STANDARD, "core/api/parsers.py"}


def test_agents_md_names_the_strict_scope() -> None:
    # The Typing rule in AGENTS.md is what an agent reads first.
    (rule,) = [
        line
        for line in AGENTS_DOC.read_text().splitlines()
        if line.startswith("Typing:")
    ]
    names = ["`apps/*/api/`", "`core/api/`", "`core/sentry.py`"]
    names += [f"`{Path(module).name}`" for module in sorted(STANDARD)]

    assert [name for name in names if name not in rule] == []
