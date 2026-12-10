"""No test is skipped, xfailed or deselected: fix the cause instead.

A blanket `noqa` or `type: ignore` is ruff's PGH004/PGH003, an unused one RUF100,
mypy's warn_unused_ignores and ty's unused-ignore-comment; every rule-scoped
suppression that stays has its reason in docs/typing.md#suppressions-that-stay.
"""

from __future__ import annotations

import re
from pathlib import PurePath

from scripts.checks._files import read_text
from scripts.checks._files import source_files

RULE = "no skip, skipif, xfail, importorskip or --deselect; fix the cause"
SKIPPED = re.compile(
    r"\bpytest\.(mark\.)?(skip|skipif|xfail)\b"
    r"|\bpytest\.importorskip\b"
    r"|\bunittest\.(skip|skipIf|skipUnless|expectedFailure)\b"
    r"|--deselect\b"
)
SCANNED_SUFFIXES = {".py", ".toml", ".cfg", ".ini", ".sh", ".yml", ".yaml"}
THIS_FILE = "scripts/checks/suppressions.py"


def problems() -> list[str]:
    found = []
    for name in source_files():
        if PurePath(name).suffix not in SCANNED_SUFFIXES or name == THIS_FILE:
            continue
        text = read_text(name) or ""
        found += [
            f"{name}:{number}: {match.group(0)}"
            for number, line in enumerate(text.splitlines(), start=1)
            for match in SKIPPED.finditer(line)
        ]
    return found
