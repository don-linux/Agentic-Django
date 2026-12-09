"""docs/asvs.md counts what its requirement rows say."""

from __future__ import annotations

import re
from collections import Counter

from scripts.checks import BASE_DIR

RULE = "the result tables of docs/asvs.md disagree with its requirement rows"
VERDICTS = ("Met", "Fixed", "Deployer", "Deviation", "Decision", "N/A")
ROW = re.compile(r"^\| V(\d+)\.\d+\.\d+ \| (L[12]) \| ([A-Za-z/]+) \|", re.MULTILINE)
CHAPTER = re.compile(r"^\| V(\d+) [^|]+((?:\| \d+ ){6})\|$", re.MULTILINE)
SUMMARY = re.compile(rf"^\| ({'|'.join(VERDICTS)}) \| (\d+) \|", re.MULTILINE)
TOTAL = re.compile(r"^\| \*\*Total\*\* \| \*\*(\d+)\*\* \|", re.MULTILINE)


def problems() -> list[str]:
    text = (BASE_DIR / "docs/asvs.md").read_text()
    rows = ROW.findall(text)
    verdicts = Counter(verdict for _, _, verdict in rows)
    found = [
        f"docs/asvs.md: unknown verdict {verdict!r}"
        for verdict in verdicts.keys() - set(VERDICTS)
    ]
    stated = {name: int(count) for name, count in SUMMARY.findall(text)}
    found.extend(
        f"Result table: {verdict} says {stated.get(verdict)}, "
        f"the rows hold {verdicts[verdict]}"
        for verdict in VERDICTS
        if stated.get(verdict) != verdicts[verdict]
    )
    total = TOTAL.search(text)
    if total is None or int(total.group(1)) != len(rows):
        found.append(f"Result table: Total does not match the {len(rows)} rows")
    by_chapter: dict[int, Counter[str]] = {}
    for chapter, _, verdict in rows:
        by_chapter.setdefault(int(chapter), Counter())[verdict] += 1
    for chapter, cells in CHAPTER.findall(text):
        counts = [int(cell) for cell in re.findall(r"\d+", cells)]
        expected = [by_chapter.get(int(chapter), Counter())[v] for v in VERDICTS]
        if counts != expected:
            found.append(
                f"By chapter: V{chapter} says {counts}, the rows hold {expected}"
            )
    return found
