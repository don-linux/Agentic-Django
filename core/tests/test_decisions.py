"""
Every decision record is numbered once, has a status, and is in the index.

See docs/decisions/README.md.
"""

from __future__ import annotations

import re
from pathlib import Path

DECISIONS = Path(__file__).resolve().parents[2] / "docs" / "decisions"
RECORD = re.compile(r"(\d{4})-[a-z0-9-]+\.md")
RECORDS = sorted(path for path in DECISIONS.glob("*.md") if RECORD.fullmatch(path.name))
STATUS = re.compile(
    r"^- Status: (Proposed|Accepted|Superseded by \d{4})$", re.MULTILINE
)
ACCEPTED = [path for path in RECORDS if "\n- Status: Accepted\n" in path.read_text()]
# The tools the template replaced, and the words of a change log. An accepted
# record may weigh a replaced tool under Alternatives; the rest of it describes
# the design as it is, not how the template got there.
HISTORY = re.compile(
    r"\bDRF\b|REST framework|django-environ|(?:[Aa]nother|change of) API framework"
    r"|\bused to\b|before this change"
)


def test_records_are_numbered_from_0001_without_gaps() -> None:
    # Every path in RECORDS matches RECORD, so the filter never drops one.
    numbers = [
        int(match.group(1))
        for path in RECORDS
        if (match := RECORD.fullmatch(path.name))
    ]

    assert numbers == list(range(1, len(numbers) + 1))


def test_every_record_has_a_title_with_its_number_and_a_status() -> None:
    broken = []
    for record in RECORDS:
        text = record.read_text()
        if not text.startswith(f"# {record.name[:4]}. "):
            broken.append(f"{record.name}: the title does not start with its number")
        if not STATUS.search(text):
            broken.append(f"{record.name}: no '- Status:' line")

    assert RECORDS, "no decision record found"
    assert not broken, "\n".join(broken)


def test_the_index_lists_every_record() -> None:
    index = (DECISIONS / "README.md").read_text()
    missing = [record.name for record in RECORDS if f"]({record.name})" not in index]

    assert RECORDS, "no decision record found"
    assert not missing, f"docs/decisions/README.md does not list: {missing}"


def _history(text: str) -> list[str]:
    return HISTORY.findall(text.split("\n## Alternatives", 1)[0])


def test_every_accepted_record_describes_the_current_design() -> None:
    told = {
        record.name: found
        for record in ACCEPTED
        if (found := _history(record.read_text()))
    }

    assert ACCEPTED, "no accepted decision record found"
    assert not told, f"These accepted records tell their history: {told}"


def test_a_record_that_tells_its_history_is_found() -> None:
    # The negative case: history before Alternatives counts, after it does not.
    record = (
        "## Context\n\nThe API used to be DRF.\n\n## Alternatives\n\n- DRF: rejected.\n"
    )

    assert _history(record) == ["used to", "DRF"]
