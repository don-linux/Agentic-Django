"""No new suppression: fix the cause instead (AGENTS.md, Suppressions).

A suppression is a `noqa`, a type-checker ignore, a skipped, xfailed or
deselected test. SUPPRESSIONS_ALLOWED lists the ones the template had when this
check landed, by file and count: the count may only go down, and an entry that
is no longer needed fails too, so the list shrinks to empty.
"""

from __future__ import annotations

import re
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
    return found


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
