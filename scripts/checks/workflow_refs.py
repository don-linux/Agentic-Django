"""A workflow checks out a commit, never a pull request's branch by name.

The base or head branch of a pull request can be deleted while its runs are
still queued or re-run: a stacked pull request's base goes when the one below
it merges. github.event.pull_request.base.sha and head.sha stay fetchable.
See docs/api.md#breaking-changes.
"""

from __future__ import annotations

import re

from scripts.checks._files import read_text
from scripts.checks._files import source_files

RULE = "check out github.event.pull_request.base.sha or head.sha, not a branch name"
BRANCH_REF = re.compile(r"^\s*ref:\s*\$\{\{\s*github\.(base_ref|head_ref)\s*\}\}")


def problems() -> list[str]:
    return [
        f"{name}:{number}: ref: github.{match.group(1)}"
        for name in source_files()
        if name.startswith(".github/workflows/")
        and (text := read_text(name)) is not None
        for number, line in enumerate(text.splitlines(), 1)
        if (match := BRANCH_REF.match(line))
    ]
