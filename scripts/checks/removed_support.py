"""What the template removed stays removed.

See docs/DECISIONS.md#code-layout and docs/cookbook/README.md.

Each entry is support that once shipped without a caller. Its recipe, when it has
one, is in docs/cookbook/.
"""

from __future__ import annotations

import re
from pathlib import PurePath

from scripts.checks._files import read_text
from scripts.checks._files import source_files

RULE = "removed support stays removed; copy the recipe from docs/cookbook/ instead"
REMOVED = {
    "get_script_prefix": "the API is served at the domain root: no script prefix",
    "FORCE_SCRIPT_NAME": "the API is served at the domain root: no script prefix",
    "SCRIPT_NAME": "the API is served at the domain root: no script prefix",
    "acreate_user": "Django's manager has no async creators; use async_to_sync",
    "acreate_superuser": "Django's manager has no async creators; use async_to_sync",
    "ConflictError": "ApplicationError already defaults to 409",
    "CONFLICT_ERRORS": "spell out {**WRITE_ERRORS, 409: ErrorSchema}",
    "UTCDateTime": "docs/cookbook/request-types.md",
    "PublicId": "docs/cookbook/request-types.md",
}
WORD = re.compile(r"\b(" + "|".join(REMOVED) + r")\b")
SCANNED_SUFFIXES = {".py", ".toml", ".yaml", ".yml", ".sh", ".cfg", ".ini"}
SKILL_PREFIX = ".agents/skills/"
THIS_FILE = "scripts/checks/removed_support.py"


def _scanned(name: str) -> bool:
    if name == THIS_FILE:
        return False
    suffix = PurePath(name).suffix
    if suffix in SCANNED_SUFFIXES:
        return True
    # Skills are Markdown: a deleted API left there would be copied into new code.
    return suffix == ".md" and name.startswith(SKILL_PREFIX)


def problems() -> list[str]:
    return [
        f"{name}:{number}: {match.group(1)} ({REMOVED[match.group(1)]})"
        for name in source_files()
        if _scanned(name) and (text := read_text(name)) is not None
        for number, line in enumerate(text.splitlines(), 1)
        for match in WORD.finditer(line)
    ]
