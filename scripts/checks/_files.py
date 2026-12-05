"""The repository's source files, as git sees them."""

from __future__ import annotations

import subprocess
from functools import cache

from scripts.checks import BASE_DIR


@cache
def source_files() -> tuple[str, ...]:
    """Tracked files plus untracked ones the ignore rules keep, repository-relative.

    Run artefacts (coverage data, caches) are ignored, so a process creating and
    deleting them while a check reads can never race the scan.
    """
    listed = subprocess.run(
        [
            "/usr/bin/env",
            "git",
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            "-z",
        ],
        cwd=BASE_DIR,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.split("\0")
    return tuple(
        sorted(name for name in listed if name and (BASE_DIR / name).is_file())
    )


def read_text(name: str) -> str | None:
    """The file's text, or None for a binary file."""
    try:
        return (BASE_DIR / name).read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return None
