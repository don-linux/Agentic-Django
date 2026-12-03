"""
Every decision record is numbered once, has a status, and is in the index.

See docs/decisions/README.md.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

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


@pytest.mark.parametrize("record", RECORDS, ids=lambda path: path.stem)
def test_a_record_has_a_title_with_its_number_and_a_status(record: Path) -> None:
    text = record.read_text()

    assert text.startswith(f"# {record.name[:4]}. ")
    assert STATUS.search(text), f"{record.name} has no '- Status:' line"


@pytest.mark.parametrize("record", RECORDS, ids=lambda path: path.stem)
def test_the_index_lists_the_record(record: Path) -> None:
    assert f"]({record.name})" in (DECISIONS / "README.md").read_text()


def _history(text: str) -> list[str]:
    return HISTORY.findall(text.split("\n## Alternatives", 1)[0])


@pytest.mark.parametrize("record", ACCEPTED, ids=lambda path: path.stem)
def test_an_accepted_record_describes_the_current_design(record: Path) -> None:
    assert _history(record.read_text()) == []


def test_a_record_that_tells_its_history_is_found() -> None:
    # The negative case: history before Alternatives counts, after it does not.
    record = (
        "## Context\n\nThe API used to be DRF.\n\n## Alternatives\n\n- DRF: rejected.\n"
    )

    assert _history(record) == ["used to", "DRF"]
