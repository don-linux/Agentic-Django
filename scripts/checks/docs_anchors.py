"""Every docs/<file>.md#<anchor> pointer outside Markdown names a real heading.

lychee checks the Markdown links (docs/ci.md#docs-lint); this covers code,
Compose, scripts and env examples.
"""

from __future__ import annotations

import re
from functools import cache
from pathlib import PurePath

from scripts.checks import BASE_DIR
from scripts.checks._files import read_text
from scripts.checks._files import source_files

RULE = "a docs/<file>.md#<anchor> pointer names a heading that does not exist"
SKIPPED_SUFFIXES = {".md", ".pyc", ".zip", ".png", ".ico"}
# A smoke floor: the scan must keep finding the pointers the code holds.
MIN_POINTERS = 50
POINTER = re.compile(r"\bdocs/([A-Za-z0-9_./-]+\.md)#([A-Za-z0-9_-]+)")
HEADING = re.compile(r"^#{1,6} +(.+?) *#* *$")


@cache
def _anchors(doc: str) -> frozenset[str]:
    # GitHub's slugs: lower case, punctuation dropped, spaces to "-", "-1" on repeats.
    seen: dict[str, int] = {}
    anchors = set()
    in_fence = False
    for line in (BASE_DIR / "docs" / doc).read_text().splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
        match = None if in_fence else HEADING.match(line)
        if match is None:
            continue
        slug = re.sub(r"[^\w\- ]", "", match.group(1).lower()).replace(" ", "-")
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        anchors.add(slug if count == 0 else f"{slug}-{count}")
    return frozenset(anchors)


def problems() -> list[str]:
    pointers = sorted(
        {
            (name, doc, anchor)
            for name in source_files()
            if PurePath(name).suffix not in SKIPPED_SUFFIXES
            and (text := read_text(name)) is not None
            for doc, anchor in POINTER.findall(text)
        }
    )
    found = (
        [] if len(pointers) > MIN_POINTERS else [f"only {len(pointers)} pointers found"]
    )
    for name, doc, anchor in pointers:
        if not (BASE_DIR / "docs" / doc).is_file():
            found.append(f"{name}: docs/{doc} does not exist")
        elif anchor not in _anchors(doc):
            found.append(f"{name}: docs/{doc} has no #{anchor}")
    return found
