"""No new suppression: fix the cause instead (AGENTS.md, Suppressions).

A suppression is a `noqa`, a type-checker ignore, a skipped, xfailed or
deselected test, or a rule a [tool.ruff.lint.per-file-ignores] entry turns off
(counted as `pyproject.toml[<glob>]`). SUPPRESSIONS_ALLOWED lists the ones the
template has, by file and count: the count may only go down, and an entry that
is no longer needed fails too, so the list shrinks.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import PurePath

from scripts.checks import BASE_DIR
from scripts.checks._files import read_text
from scripts.checks._files import source_files

RULE = "no new noqa, type-checker ignore, skip, xfail or --deselect; fix the cause"
SUPPRESSION = re.compile(
    r"#\s*(ruff:\s*)?noqa\b"
    r"|#\s*(type|pyright|ty|mypy):\s*ignore\b"
    r"|\bpytest\.(mark\.)?(skip|skipif|xfail)\b"
    r"|\bpytest\.importorskip\b"
    r"|--deselect\b"
)
SCANNED_SUFFIXES = {".py", ".toml", ".cfg", ".ini", ".sh", ".yml", ".yaml"}
ALLOWED_FILE = BASE_DIR / "scripts" / "checks" / "suppressions-allowed.txt"
THIS_FILE = "scripts/checks/suppressions.py"
# The prose that explains the ignore syntax, not a suppression.
EXPLAINED = re.compile(r"^\s*#\s.*`#\s*(type|pyright|ty):\s*ignore")


def counts() -> dict[str, int]:
    found: dict[str, int] = {}
    for name in source_files():
        if PurePath(name).suffix not in SCANNED_SUFFIXES or name == THIS_FILE:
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
    return found | per_file_ignores()


def per_file_ignores() -> dict[str, int]:
    """Count the rules each per-file-ignores glob of pyproject.toml turns off."""
    ruff = tomllib.loads((BASE_DIR / "pyproject.toml").read_text())["tool"]["ruff"]
    table: dict[str, list[str]] = ruff["lint"]["per-file-ignores"]
    return {f"pyproject.toml[{glob}]": len(codes) for glob, codes in table.items()}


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
