"""Every action a workflow runs is pinned to a commit, every image to a digest.

A tag such as v4 can be moved to other code by whoever controls the action's
repository; a full commit SHA cannot. Dependabot updates the SHA and keeps the
version comment next to it (docs/ci.md#dependabot). An action inside this
repository is named with GitHub's self-repository syntax ($/...), which resolves
to the running commit; the workspace path (./...) runs whatever the job's files
hold at that step. See docs/supply-chain.md#pins.
"""

from __future__ import annotations

import re

from scripts.checks._files import read_text
from scripts.checks._files import source_files

RULE = (
    "pin every action to a full commit SHA, every docker:// image to a digest, "
    "and name this repository's actions with $/"
)
USES = re.compile(r"^\s*(?:-\s+)?uses:\s*['\"]?([^\s'\"#]+)")
PINNED = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")
IMAGE_PINNED = re.compile(r"^docker://\S+@sha256:[0-9a-f]{64}$")


def _workflow_files() -> list[str]:
    return [
        name
        for name in source_files()
        if name.startswith((".github/workflows/", ".github/actions/"))
        and name.endswith((".yml", ".yaml"))
    ]


def _unpinned(ref: str) -> bool:
    if ref.startswith("$/"):
        return False
    if ref.startswith("docker://"):
        return not IMAGE_PINNED.match(ref)
    return not PINNED.match(ref)


def problems() -> list[str]:
    return [
        f"{name}:{number}: {match.group(1)}"
        for name in _workflow_files()
        if (text := read_text(name)) is not None
        for number, line in enumerate(text.splitlines(), 1)
        if (match := USES.match(line)) and _unpinned(match.group(1))
    ]
