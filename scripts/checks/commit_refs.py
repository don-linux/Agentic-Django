"""No document cites a commit by its hash.

A hash points at nothing in a project created from the template, or after a
squash merge: name the file, the test or the setting that holds the change.
"""

from __future__ import annotations

import re

from scripts.checks._files import read_text
from scripts.checks._files import source_files

RULE = "docs/development.md#repository-checks"
# A short or full commit hash in code formatting: hex with a letter and a digit.
COMMIT = re.compile(r"`(?=[0-9a-f]*[a-f])(?=[0-9a-f]*[0-9])([0-9a-f]{7,40})`")


def problems() -> list[str]:
    found = []
    for name in source_files():
        if not name.endswith(".md"):
            continue
        text = read_text(name) or ""
        for number, line in enumerate(text.splitlines(), start=1):
            found += [
                f"{name}:{number}: cites commit {match.group(1)}: name what holds "
                "the change instead"
                for match in COMMIT.finditer(line)
            ]
    return found
