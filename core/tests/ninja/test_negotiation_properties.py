"""core.api.negotiation._acceptable: RFC 9110's Accept rules as properties and a table.

ADR 0015 and docs/api.md#representation state the rules. test_not_acceptable.py
keeps one HTTP example of each; here the properties cover the combinations, and
the table keeps every header an example once checked.
"""

from __future__ import annotations

from django.test import RequestFactory
from hypothesis import assume
from hypothesis import example
from hypothesis import given
from hypothesis import settings
from hypothesis import strategies as st
from hypothesis.strategies import DrawFn

from core.api.negotiation import _acceptable

JSON = "application/json"
HTML = "text/html"
SCHEMA_TYPES = (
    "application/vnd.oai.openapi",
    "application/yaml",
    "application/vnd.oai.openapi+json",
    JSON,
)
PRODUCED = (JSON, HTML)
RANGES = (
    "*/*",
    "application/*",
    "text/*",
    JSON,
    HTML,
    "application/xml",
    "text/plain",
    # Not media ranges (RFC 9110 section 12.5.1): they match nothing.
    "*/json",
    "*/html",
)
PARAMETERS = ("charset=utf-8", "indent=2", "level=1")
ZERO = ("0", "0.", "0.0", "0.00", "0.000")
ABOVE_ZERO = ("0.001", "0.5", "1", "1.0", "1.000")
# Every run checks the same headers, until Hypothesis is upgraded.
SAME_EXAMPLES = settings(
    max_examples=200, deadline=None, derandomize=True, database=None
)


def _members(count: int) -> list[str]:
    return [f"text/x-{i}" for i in range(count)]


ACCEPTED: list[tuple[str | None, str]] = [
    ("*/*", JSON),
    ("*/*, */json;q=0", JSON),
    ("*/*, application/*;charset=utf-8;q=0", JSON),
    ("*/*, application/json;;charset=utf-8;q=0", JSON),
    ("*/*, application/json;charset=utf-8;q=0", JSON),
    ("*/*, application/yaml;q=0", JSON),
    ("*/*;q=0, application/json", JSON),
    ("*/json, application/json", JSON),
    ("*/json;q=0, application/json", JSON),
    ("*/yaml, */*", JSON),
    (", , , " + ", ".join([*_members(80), JSON]), JSON),
    (", application/json", JSON),
    ("application/*", JSON),
    ("application/json, application/json;q=0", JSON),
    ("application/json;", JSON),
    ("application/json;charset=utf-8;q=0, application/json", JSON),
    ("application/json;indent=2;q=0, application/*", JSON),
    (JSON + ";p=" + "a" * 300, JSON),
    ('application/json;q="1"', JSON),
    ("application/json;q=0.001", JSON),
    ("application/json;q=1", JSON),
    ("application/xml;q=0, */*", JSON),
    ("application/yaml;q=0, application/json", JSON),
    ("text/*;q=0, */*", JSON),
    ("text/html;q=0, application/json", JSON),
    (", ".join([*_members(64), JSON]), JSON),
    ("text/x-a;p=" + "b" * 9000 + ", " + JSON, JSON),
    (None, JSON),
    ("text/*", HTML),
    ("text/html, text/html;level=1;q=0", HTML),
    (None, HTML),
]
REFUSED: list[tuple[str | None, str]] = [
    (" ", JSON),
    ("", JSON),
    ("*/*, application/*;q=0", JSON),
    ("*/*, application/json; ;q=0", JSON),
    ("*/*, application/json;;q=0", JSON),
    ("*/*, application/json;q=0", JSON),
    ("*/*, application/json;q=0, application/json;charset=utf-8;q=0", JSON),
    ("*/*, application/json;q=0;", JSON),
    (", ".join(["*/*", *(f"{media};q=0" for media in SCHEMA_TYPES)]), JSON),
    ("*/*;q=0", JSON),
    ("*/*json", JSON),
    ("*/html", JSON),
    ("*/json", JSON),
    ("*/json, application/json;indent=2;q=0", JSON),
    ("*/yaml", JSON),
    ("application/*, application/json;q=0", JSON),
    ("application/*;q=0", JSON),
    ("application/json;Q=0.", JSON),
    ("application/json;indent=2;q=0", JSON),
    ("application/json;indent=2;q=0, application/json;q=0", JSON),
    (
        ", ".join(
            [
                "application/json;indent=2;q=0",
                *(f"{media};q=0" for media in SCHEMA_TYPES[:-1]),
            ]
        ),
        JSON,
    ),
    ('application/json;q="0"', JSON),
    ("application/json;q=0", JSON),
    ("application/json;q=0, */*", JSON),
    (", ".join(f"{media};q=0" for media in SCHEMA_TYPES), JSON),
    ("application/vnd.oai.openapi", JSON),
    ("application/xml", JSON),
    ("application/yaml", JSON),
    ("text/*", JSON),
    ("text/html", JSON),
    ("text/html, application/json;q=0", JSON),
    ("text/plain", JSON),
    ("text/yaml", JSON),
    (" ", HTML),
    ("", HTML),
    ("*/*, text/*;q=0", HTML),
    ("*/*json", HTML),
    ("*/json", HTML),
    ("*/yaml", HTML),
    ("text/html;level=1;q=0", HTML),
    ("text/html;q=0", HTML),
    ("text/html;q=0, */*", HTML),
]


def _acceptable_to(accept: str | None, produced: str) -> bool:
    headers = {} if accept is None else {"Accept": accept}
    return _acceptable(RequestFactory().get("/", headers=headers), [produced])


def test_the_table_of_accept_headers() -> None:
    wrong = [
        (accept, produced, expected)
        for expected, table in ((True, ACCEPTED), (False, REFUSED))
        for accept, produced in table
        if _acceptable_to(accept, produced) is not expected
    ]

    assert not wrong, "(Accept, media type, expected) the negotiation gets wrong: " + (
        "; ".join(
            f"{accept!r:.60} {produced} {expected}"
            for accept, produced, expected in wrong
        )
    )


@st.composite
def _member(draw: DrawFn) -> str:
    media_range = draw(st.sampled_from(RANGES))
    weight = draw(st.sampled_from((None, *ZERO, *ABOVE_ZERO)))
    parameters = [] if weight is None else [f"q={weight}"]
    if draw(st.booleans()):
        parameters.append(draw(st.sampled_from(PARAMETERS)))
    return ";".join([media_range, *draw(st.permutations(parameters))])


_headers = st.lists(_member(), max_size=5)


@SAME_EXAMPLES
@given(_headers, st.sampled_from(PRODUCED), st.data())
def test_the_order_of_the_members_does_not_count(
    members: list[str], produced: str, data: st.DataObject
) -> None:
    shuffled = data.draw(st.permutations(members))

    assert _acceptable_to(", ".join(members), produced) == _acceptable_to(
        ", ".join(shuffled), produced
    )


@SAME_EXAMPLES
@given(_headers, st.sampled_from(PRODUCED))
@example([], JSON)
def test_case_and_spaces_around_separators_do_not_count(
    members: list[str], produced: str
) -> None:
    loud = " ,  ".join(" ; ".join(member.split(";")).upper() for member in members)

    assert _acceptable_to(", ".join(members), produced) == _acceptable_to(
        loud + " ", produced
    )


@SAME_EXAMPLES
@given(_headers, st.sampled_from(PRODUCED), st.sampled_from(("1", "1.0", "1.000")))
def test_the_media_type_with_q_1_is_acceptable(
    members: list[str], produced: str, q: str
) -> None:
    assert _acceptable_to(", ".join([*members, f"{produced};q={q}"]), produced)


def _takes_it_above_zero(member: str, produced: str) -> bool:
    media_range, *parameters = member.split(";")
    weights = [parameter[2:] for parameter in parameters if parameter.startswith("q=")]
    return media_range == produced and not (weights and weights[0] in ZERO)


@SAME_EXAMPLES
@given(_headers, st.sampled_from(PRODUCED), st.sampled_from(ZERO))
@example([], JSON, "0.000")
def test_the_media_type_with_q_0_is_not_acceptable(
    members: list[str], produced: str, q: str
) -> None:
    # Unless another member names the media type itself above 0: of two equally
    # specific ranges, one above 0 wins (RFC 9110 leaves that case open).
    assume(not any(_takes_it_above_zero(member, produced) for member in members))

    assert not _acceptable_to(", ".join([*members, f"{produced};q={q}"]), produced)
