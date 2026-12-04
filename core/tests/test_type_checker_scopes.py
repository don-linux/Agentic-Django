"""
The type checkers' path globs match files, and ty's API rules cover every module
pyright checks in strict mode.

ty applies a [[tool.ty.overrides]] glob that matches nothing without a word, so
a renamed directory or a mistyped glob would switch its rules off silently.
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parents[2]


def _config() -> dict[str, Any]:
    return tomllib.loads((BASE_DIR / "pyproject.toml").read_text())["tool"]


def _ty_override_globs() -> list[str]:
    return [
        glob
        for override in _config()["ty"]["overrides"]
        for glob in override["include"]
    ]


def _python_files(globs: list[str]) -> set[str]:
    """The modules the globs name: a matched directory stands for all of its own."""
    files: set[Path] = set()
    for glob in globs:
        for path in BASE_DIR.glob(glob):
            files |= set(path.rglob("*.py")) if path.is_dir() else {path}
    return {
        path.relative_to(BASE_DIR).as_posix() for path in files if path.suffix == ".py"
    }


def _unmatched(globs: list[str]) -> list[str]:
    return [glob for glob in globs if not _python_files([glob])]


def test_every_ty_override_glob_matches_a_python_file() -> None:
    assert _unmatched(_ty_override_globs()) == []


def test_a_glob_that_matches_no_python_file_is_found() -> None:
    # The negative cases: a mistyped directory, and a directory with no module.
    assert _unmatched(["apps/*/apis/**", "docs/**", "core/api/**"]) == [
        "apps/*/apis/**",
        "docs/**",
    ]


def test_ty_api_rules_cover_every_pyright_strict_module() -> None:
    strict = _python_files(_config()["pyright"]["strict"])

    assert "apps/users/api/views.py" in strict
    assert strict - _python_files(_ty_override_globs()) == set()


def test_a_strict_module_outside_the_ty_override_is_found() -> None:
    globs = [glob for glob in _ty_override_globs() if glob != "core/sentry.py"]

    assert _python_files(_config()["pyright"]["strict"]) - _python_files(globs) == {
        "core/sentry.py"
    }
