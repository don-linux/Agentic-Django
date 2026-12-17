"""The type checkers' globs match files, and pyrefly's strict scope matches ty.

Neither checker warns about a glob that matches nothing, so a renamed directory
would switch a check off silently. Every core/api module is in that strict
scope. A `# pyrefly:` comment in a file pyrefly's excludes drop is never read.
"""

from __future__ import annotations

import re
import tokenize

from scripts.checks import BASE_DIR
from scripts.checks import _toml

RULE = "docs/typing.md#strict-api"
PYREFLY_COMMENT = re.compile(r"#\s*pyrefly:")
# pyrefly 1.5 has no ignore-without-code, so a blanket ignore still
# suppresses the line. The comment has to name its rule.
BLANKET_PYREFLY_IGNORE = re.compile(r"#\s*pyrefly:\s*ignore\b(?!\s*\[)")
SOURCES = ("apps", "config", "core", "scripts")
# Modules kept out of the strict unknown rules. Each needs a row under
# Permanent in docs/typing.md. None today: pyrefly reads allauth's source,
# so auth.py stays in the strict set (docs/typing.md#strict-api).
STANDARD: set[str] = set()
# Pyrefly appends these unless disable-project-excludes-heuristics is set.
DEFAULT_EXCLUDES = (
    "**/node_modules/**",
    "**/__pycache__/**",
    "**/*venv/**",
    "**/.[!/.]*/**",
)
# The code the strict sub-config turns on. Only the first sub-config that sets
# `errors` applies (pyrefly: sub-config option selection).
STRICT_MARK = "unknown-variable-type"


def _files(globs: list[str]) -> set[str]:
    found = set()
    for glob in globs:
        for path in BASE_DIR.glob(glob):
            for module in path.rglob("*.py") if path.is_dir() else [path]:
                if module.suffix == ".py":
                    found.add(module.relative_to(BASE_DIR).as_posix())
    return found


def _matches(subconfig: _toml.Table) -> list[str]:
    value = subconfig["matches"]
    if isinstance(value, str):
        return [value]
    return _toml.strings(value)


def _errors(subconfig: _toml.Table) -> _toml.Table | None:
    value = subconfig.get("errors")
    if not isinstance(value, dict):
        return None
    return _toml.table(value)


def _pyrefly_comments(path: str) -> list[int]:
    with (BASE_DIR / path).open("rb") as source:
        return [
            token.start[0]
            for token in tokenize.tokenize(source.readline)
            if token.type == tokenize.COMMENT and PYREFLY_COMMENT.search(token.string)
        ]


def problems() -> list[str]:
    tool = _toml.table(_toml.read(BASE_DIR / "pyproject.toml")["tool"])
    ty = [
        glob
        for override in _toml.tables(_toml.table(tool["ty"])["overrides"])
        for glob in _toml.strings(override["include"])
    ]
    pyrefly = _toml.table(tool["pyrefly"])
    subconfigs = _toml.tables(pyrefly["sub-config"])
    matched: list[tuple[_toml.Table, set[str]]] = []
    globs: list[str] = []
    for subconfig in subconfigs:
        sub_globs = _matches(subconfig)
        globs.extend(sub_globs)
        matched.append((subconfig, _files(sub_globs)))
    found = [f"glob matches no module: {g}" for g in ty + globs if not _files([g])]

    def strict(path: str) -> bool:
        for subconfig, files in matched:
            if path not in files:
                continue
            errors = _errors(subconfig)
            if errors is None:
                continue
            return errors.get(STRICT_MARK) in {"error", True}
        return False

    covered = {path for _, files in matched for path in files}
    strict_files = {path for path in covered if strict(path)}
    ty_files = _files(ty)
    found += [
        f"strict but outside the ty override: {m}"
        for m in sorted(strict_files - ty_files)
    ]
    found += [
        f"pyrefly and ty differ on: {m}"
        for m in sorted((ty_files - strict_files) ^ STANDARD)
    ]
    core_api = {
        p.relative_to(BASE_DIR).as_posix() for p in (BASE_DIR / "core/api").glob("*.py")
    }
    found += [
        f"core/api module not strict: {m}"
        for m in sorted(core_api - strict_files - STANDARD)
    ]
    found += [
        f"documented as standard but strict: {m}"
        for m in sorted(STANDARD & strict_files)
    ]
    permanent = (BASE_DIR / "docs/typing.md").read_text().split("### Permanent", 1)[1]
    permanent = permanent.split("\n### ", 1)[0]
    found += [
        f"no row in docs/typing.md#permanent: {m}"
        for m in sorted(STANDARD)
        if f"`{m}`" not in permanent
    ]
    modules = {p.relative_to(BASE_DIR).as_posix() for p in BASE_DIR.glob("*.py")}
    for source in SOURCES:
        modules |= {
            p.relative_to(BASE_DIR).as_posix()
            for p in (BASE_DIR / source).rglob("*.py")
        }
    excludes = (
        _toml.strings(pyrefly["project-excludes"])
        if "project-excludes" in pyrefly
        else []
    )
    if pyrefly.get("disable-project-excludes-heuristics") is not True:
        excludes = [*excludes, *DEFAULT_EXCLUDES]
    excluded = _files(excludes)
    included = (
        _files(_toml.strings(pyrefly["project-includes"]))
        if "project-includes" in pyrefly
        else modules
    )
    unread = (modules - included) | (modules & excluded)
    found += [
        f"{m}:{line}: a pyrefly comment pyrefly never reads"
        for m in sorted(unread)
        for line in _pyrefly_comments(m)
    ]
    found += [
        f"{m}:{line}: a pyrefly ignore must name its rule"
        for m in sorted(modules - unread)
        for line in _blanket_pyrefly_ignores(m)
    ]
    return found


def _blanket_pyrefly_ignores(path: str) -> list[int]:
    with (BASE_DIR / path).open("rb") as source:
        return [
            token.start[0]
            for token in tokenize.tokenize(source.readline)
            if token.type == tokenize.COMMENT
            and BLANKET_PYREFLY_IGNORE.search(token.string)
        ]
