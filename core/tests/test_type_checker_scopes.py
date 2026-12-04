"""
The type checkers' path globs match files, pyright checks exactly the files ty
holds to its API rules, both cover every module pyright checks in strict mode,
and no `# pyright:` comment sits where pyright never reads it.

Neither checker warns about a glob that matches nothing: ty applies such a
[[tool.ty.overrides]] entry to no file, and pyright's include leaves the files
out. A renamed directory or a mistyped glob would switch the checks off
silently.
"""

from __future__ import annotations

import re
import tokenize
import tomllib
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parents[2]
# A `*` that is not half of a `**`.
SINGLE_STAR = re.compile(r"(?<!\*)\*(?!\*)")
PYRIGHT_COMMENT = re.compile(r"#\s*pyright:")
# The Python the checkers read; pyright's defaults skip hidden directories.
SOURCES = ("apps", "config", "core", "scripts")


def _config() -> dict[str, Any]:
    return tomllib.loads((BASE_DIR / "pyproject.toml").read_text())["tool"]


def _ty_override_globs() -> list[str]:
    return [
        glob
        for override in _config()["ty"]["overrides"]
        for glob in override["include"]
    ]


def _pyright_include() -> list[str]:
    return _config()["pyright"]["include"]


def _pyright_strict() -> set[str]:
    return _python_files(_config()["pyright"]["strict"])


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


def _single_star(globs: list[str]) -> list[str]:
    return [glob for glob in globs if SINGLE_STAR.search(glob)]


def _repository_modules() -> set[str]:
    paths = [*BASE_DIR.glob("*.py")]
    for source in SOURCES:
        paths += (BASE_DIR / source).rglob("*.py")
    return {path.relative_to(BASE_DIR).as_posix() for path in paths}


def _pyright_comment_lines(path: Path) -> list[int]:
    """The lines whose comment speaks to pyright; a string never counts."""
    with path.open("rb") as source:
        return [
            token.start[0]
            for token in tokenize.tokenize(source.readline)
            if token.type == tokenize.COMMENT and PYRIGHT_COMMENT.search(token.string)
        ]


def test_every_glob_matches_a_python_file() -> None:
    assert _unmatched(_ty_override_globs()) == []
    assert _unmatched(_pyright_include()) == []


def test_a_glob_that_matches_no_python_file_is_found() -> None:
    # The negative cases: a mistyped directory, and a directory with no module.
    assert _unmatched(["apps/*/apis/**", "docs/**", "core/api/**"]) == [
        "apps/*/apis/**",
        "docs/**",
    ]


def test_ty_api_rules_cover_every_pyright_strict_module() -> None:
    assert "apps/users/api/views.py" in _pyright_strict()
    assert _pyright_strict() - _python_files(_ty_override_globs()) == set()


def test_a_strict_module_outside_the_ty_override_is_found() -> None:
    globs = [glob for glob in _ty_override_globs() if glob != "core/sentry.py"]

    assert _pyright_strict() - _python_files(globs) == {"core/sentry.py"}


def test_pyright_checks_the_files_ty_holds_to_its_api_rules() -> None:
    # Every strict module, and the two core/api modules in standard mode.
    pyright = _python_files(_pyright_include())

    assert {"core/api/auth.py", "core/api/cursor.py"} <= pyright
    assert pyright == _python_files(_ty_override_globs())


def test_a_module_left_out_of_the_pyright_include_is_found() -> None:
    include = [glob for glob in _pyright_include() if glob != "core/sentry.py"]

    assert _python_files(_ty_override_globs()) - _python_files(include) == {
        "core/sentry.py"
    }


def test_the_pyright_include_has_no_single_star() -> None:
    # In include, pyright matches no directory through a single `*`, and says
    # nothing: `apps/*/api` would leave every app's endpoints unchecked, though
    # Path.glob above matches it. `**` works in both.
    assert _single_star(_pyright_include()) == []


def test_a_single_star_is_found() -> None:
    globs = ["apps/*/api", "apps/**/api", "core/*.py", "core/api/**"]

    assert _single_star(globs) == ["apps/*/api", "core/*.py"]


def test_no_pyright_comment_outside_the_files_pyright_checks() -> None:
    # pyright fails on a stale suppression only in a file it checks: anywhere
    # else its suppression comment is never read, and never reported once it
    # is no longer needed.
    outside = _repository_modules() - _python_files(_pyright_include())

    assert "apps/users/models.py" in outside
    assert {
        module: lines
        for module in sorted(outside)
        if (lines := _pyright_comment_lines(BASE_DIR / module))
    } == {}


def test_a_pyright_comment_is_found(tmp_path: Path) -> None:
    module = tmp_path / "services.py"
    module.write_text(
        'x = int("a")  # type: ignore[arg-type]  # pyright: ignore[reportCallIssue]\n'
        'note = "# pyright: ignore"\n'
        "# pyright: basic\n"
    )

    assert _pyright_comment_lines(module) == [1, 3]
