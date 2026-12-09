"""No new suppression: fix the cause instead (AGENTS.md, Suppressions).

A suppression is a `noqa`, a type-checker ignore, a ShellCheck, hadolint or
zizmor directive, a skipped, xfailed or deselected test, a rule a
[tool.ruff.lint.per-file-ignores] entry turns off
(counted as `pyproject.toml[<glob>]`), or an explicit `Any` in the code of
apps/, config/ and core/ (counted as `typing.Any:<file>`; tests and migrations
are free to use it). SUPPRESSIONS_ALLOWED lists the ones the
template has, by file and count: the count may only go down, and an entry that
is no longer needed fails too, so the list shrinks.
"""

from __future__ import annotations

import ast
import re
from pathlib import PurePath

from scripts.checks import BASE_DIR
from scripts.checks import _toml
from scripts.checks._files import read_text
from scripts.checks._files import source_files

RULE = (
    "no new noqa, type-checker ignore, linter directive, skip, xfail or "
    "--deselect; fix the cause"
)
SUPPRESSION = re.compile(
    r"#\s*(ruff:\s*)?noqa\b"
    r"|#\s*(type|pyright|ty|mypy):\s*ignore\b"
    r"|\bpytest\.(mark\.)?(skip|skipif|xfail)\b"
    r"|\bpytest\.importorskip\b"
    r"|--deselect\b"
    r"|#\s*shellcheck\s+disable="
    r"|#\s*hadolint\s+ignore="
    r"|#\s*zizmor:\s*ignore\b"
)
SCANNED_SUFFIXES = {".py", ".toml", ".cfg", ".ini", ".sh", ".yml", ".yaml"}
SCANNED_NAMES = {"Dockerfile"}
ALLOWED_FILE = BASE_DIR / "scripts" / "checks" / "suppressions-allowed.txt"
THIS_FILE = "scripts/checks/suppressions.py"
# The prose that explains the ignore syntax, not a suppression.
EXPLAINED = re.compile(r"^\s*#\s.*`#\s*(type|pyright|ty):\s*ignore")


def counts() -> dict[str, int]:
    found: dict[str, int] = {}
    for name in source_files():
        path = PurePath(name)
        scanned = path.suffix in SCANNED_SUFFIXES or path.name in SCANNED_NAMES
        if not scanned or name == THIS_FILE:
            continue
        text = read_text(name)
        if text is None:
            continue
        hits = sum(
            len(SUPPRESSION.findall(line))
            for line in text.splitlines()
            if not EXPLAINED.match(line)
        )
        if hits:
            found[name] = hits
    return found | per_file_ignores() | explicit_any()


def _is_production(name: str) -> bool:
    return (
        PurePath(name).suffix == ".py"
        and name.split("/", maxsplit=1)[0] in {"apps", "config", "core"}
        and "/tests/" not in name
        and "/migrations/" not in name
        and PurePath(name).name != "conftest.py"
    )


def _uses_of_any(source: str) -> int:
    """How many times the code names typing.Any: `Any` or `typing.Any`."""
    return sum(
        (isinstance(node, ast.Name) and node.id == "Any")
        or (isinstance(node, ast.Attribute) and node.attr == "Any")
        for node in ast.walk(ast.parse(source))
    )


def explicit_any() -> dict[str, int]:
    """Count the explicit `Any` of each production file."""
    found: dict[str, int] = {}
    for name in source_files():
        text = read_text(name) if _is_production(name) else None
        if text is not None and (hits := _uses_of_any(text)):
            found[f"typing.Any:{name}"] = hits
    return found


def per_file_ignores() -> dict[str, int]:
    """Count the rules each per-file-ignores glob of pyproject.toml turns off."""
    tool = _toml.table(_toml.read(BASE_DIR / "pyproject.toml")["tool"])
    lint = _toml.table(_toml.table(tool["ruff"])["lint"])
    ignores = _toml.table(lint["per-file-ignores"])
    return {
        f"pyproject.toml[{glob}]": len(_toml.strings(codes))
        for glob, codes in ignores.items()
    }


def allowed() -> dict[str, int]:
    rows = (
        line.split()
        for line in ALLOWED_FILE.read_text().splitlines()
        if line.strip() and not line.startswith("#")
    )
    return {name: int(count) for count, name in rows}


def problems() -> list[str]:
    now, before = counts(), allowed()
    found = [
        f"{name}: {count} suppressions, {before.get(name, 0)} allowed"
        for name, count in sorted(now.items())
        if count > before.get(name, 0)
    ]
    found += [
        f"{name}: {before[name]} allowed but {now.get(name, 0)} left; lower the count"
        for name in sorted(before)
        if now.get(name, 0) < before[name]
    ]
    return found
