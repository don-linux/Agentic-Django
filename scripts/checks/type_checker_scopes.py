"""The type checkers' globs match files, and pyright and ty cover the same modules.

Neither checker warns about a glob that matches nothing, so a renamed directory
would switch a check off silently. core/api is strict except a documented module.
"""

from __future__ import annotations

import re
import tokenize

from scripts.checks import BASE_DIR
from scripts.checks import _toml

RULE = "docs/typing.md#strict-api"
SINGLE_STAR = re.compile(r"(?<!\*)\*(?!\*)")
PYRIGHT_COMMENT = re.compile(r"#\s*pyright:")
SOURCES = ("apps", "config", "core", "scripts")
# Standard mode, with its row in docs/typing.md#permanent: allauth ships no types.
STANDARD = {"core/api/auth.py"}


def _files(globs: list[str]) -> set[str]:
    found = set()
    for glob in globs:
        for path in BASE_DIR.glob(glob):
            for module in path.rglob("*.py") if path.is_dir() else [path]:
                if module.suffix == ".py":
                    found.add(module.relative_to(BASE_DIR).as_posix())
    return found


def _pyright_comments(path: str) -> list[int]:
    with (BASE_DIR / path).open("rb") as source:
        return [
            token.start[0]
            for token in tokenize.tokenize(source.readline)
            if token.type == tokenize.COMMENT and PYRIGHT_COMMENT.search(token.string)
        ]


def problems() -> list[str]:
    tool = _toml.table(_toml.read(BASE_DIR / "pyproject.toml")["tool"])
    ty = [
        glob
        for override in _toml.tables(_toml.table(tool["ty"])["overrides"])
        for glob in _toml.strings(override["include"])
    ]
    pyright = _toml.table(tool["pyright"])
    include = _toml.strings(pyright["include"])
    strict_globs = _toml.strings(pyright["strict"])
    strict = _files(strict_globs)
    found = [f"glob matches no module: {g}" for g in ty + include if not _files([g])]
    found += [
        f"single * in the pyright include: {g}"
        for g in include
        if SINGLE_STAR.search(g)
    ]
    found += [
        f"strict but outside the ty override: {m}" for m in sorted(strict - _files(ty))
    ]
    found += [
        f"pyright and ty differ on: {m}" for m in sorted(_files(include) ^ _files(ty))
    ]
    core_api = {
        p.relative_to(BASE_DIR).as_posix() for p in (BASE_DIR / "core/api").glob("*.py")
    }
    found += [
        f"core/api module not strict: {m}"
        for m in sorted(core_api - set(strict_globs) - STANDARD)
    ]
    found += [
        f"documented as standard but strict: {m}" for m in sorted(STANDARD & strict)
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
    found += [
        f"{m}:{line}: a pyright comment pyright never reads"
        for m in sorted(modules - _files(include))
        for line in _pyright_comments(m)
    ]
    return found
