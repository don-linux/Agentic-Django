from __future__ import annotations

from typing import TYPE_CHECKING
from typing import Any

import pytest
from axes.helpers import get_client_ip_address
from django.test import RequestFactory
from django.test import override_settings
from hypothesis import given
from hypothesis import settings
from hypothesis import strategies as st

from core.net import get_client_ip

if TYPE_CHECKING:
    from django.http import HttpRequest
    from hypothesis.strategies import DrawFn

    from conftest import TrustedProxies


def _request(xff: str | None = None) -> HttpRequest:
    extra: dict[str, Any] = {"REMOTE_ADDR": "172.18.0.1"}
    if xff is not None:
        extra["HTTP_X_FORWARDED_FOR"] = xff
    return RequestFactory().get("/", **extra)


@pytest.mark.parametrize(
    ("num_proxies", "xff", "expected"),
    [
        # No proxy trusted, no header, and fewer hops than trusted proxies.
        (0, "203.0.113.7", "172.18.0.1"),
        (1, None, "172.18.0.1"),
        (3, "203.0.113.7, 10.0.0.2", "203.0.113.7"),
    ],
)
def test_client_ip_trusts_only_the_configured_proxies(
    num_proxies: int,
    xff: str | None,
    expected: str,
    trusted_proxies: TrustedProxies,
) -> None:
    with trusted_proxies(num_proxies):
        assert get_client_ip(_request(xff)) == expected


ADDRESSES = st.ip_addresses().map(str)


@st.composite
def _forwarded_chains(draw: DrawFn) -> tuple[int, list[str], list[str]]:
    # The hops the trusted proxies appended, the number of them trusted, and
    # what the client wrote in the header before them.
    appended = draw(st.lists(ADDRESSES, min_size=1, max_size=4))
    trusted = draw(st.integers(min_value=1, max_value=len(appended)))
    forged = draw(
        st.lists(ADDRESSES | st.sampled_from(["", " ", "unknown"]), max_size=4)
    )
    return trusted, forged, appended


# Every run checks the same chains, until Hypothesis is upgraded.
@settings(max_examples=300, deadline=None, derandomize=True, database=None)
@given(_forwarded_chains())
def test_what_the_client_writes_before_the_trusted_hops_does_not_count(
    chain: tuple[int, list[str], list[str]],
) -> None:
    trusted, forged, appended = chain
    xff = ", ".join([*forged, *appended])

    with override_settings(TRUSTED_PROXY_COUNT=trusted):
        assert get_client_ip(_request(xff)) == appended[-trusted], xff


@pytest.mark.parametrize("xff", ["", "   ", ",", "  ,  "])
def test_a_header_without_an_address_falls_back_to_remote_addr(
    xff: str, trusted_proxies: TrustedProxies
) -> None:
    with trusted_proxies(1):
        assert get_client_ip(_request(xff)) == "172.18.0.1"


@pytest.mark.parametrize(
    ("num_proxies", "xff", "expected"),
    [
        (1, "6.6.6.6, ", "6.6.6.6"),
        (1, "6.6.6.6,,", "6.6.6.6"),
        (2, "203.0.113.7, , 10.0.0.2", "203.0.113.7"),
    ],
)
def test_blank_hops_are_skipped(
    num_proxies: int, xff: str, expected: str, trusted_proxies: TrustedProxies
) -> None:
    with trusted_proxies(num_proxies):
        assert get_client_ip(_request(xff)) == expected


def test_axes_uses_the_shared_client_ip_rule(trusted_proxies: TrustedProxies) -> None:
    with trusted_proxies(1):
        request = _request("6.6.6.6, 203.0.113.7")

        assert get_client_ip_address(request) == "203.0.113.7"


def test_the_proxy_count_is_the_django_setting() -> None:
    # The client IP must not depend on the API framework (docs/api.md#throttling).
    with override_settings(TRUSTED_PROXY_COUNT=1):
        assert get_client_ip(_request("6.6.6.6, 203.0.113.7")) == "203.0.113.7"


def test_without_remote_addr_the_client_ip_is_empty(
    trusted_proxies: TrustedProxies,
) -> None:
    request = RequestFactory().get("/")
    del request.META["REMOTE_ADDR"]

    with trusted_proxies(0):
        assert get_client_ip(request) == ""
