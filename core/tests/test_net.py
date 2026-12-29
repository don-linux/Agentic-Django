from __future__ import annotations

from typing import TYPE_CHECKING
from typing import Any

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


def test_outside_production_a_forwarded_header_does_not_count() -> None:
    # Local and test run without a proxy (TRUSTED_PROXY_COUNT = 0 in base.py),
    # so a client-written X-Forwarded-For must not pick the client IP.
    assert get_client_ip(_request("203.0.113.7")) == "172.18.0.1"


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


def test_fewer_hops_than_trusted_proxies_take_the_leftmost(
    trusted_proxies: TrustedProxies,
) -> None:
    with trusted_proxies(3):
        assert get_client_ip(_request("203.0.113.7, 10.0.0.2")) == "203.0.113.7"


def test_a_header_without_an_address_falls_back_to_remote_addr(
    trusted_proxies: TrustedProxies,
) -> None:
    with trusted_proxies(1):
        assert get_client_ip(_request("  ,  ")) == "172.18.0.1"


def test_axes_uses_the_shared_client_ip_rule(trusted_proxies: TrustedProxies) -> None:
    with trusted_proxies(1):
        request = _request("6.6.6.6, 203.0.113.7")

        assert get_client_ip_address(request) == "203.0.113.7"


def test_without_remote_addr_the_client_ip_is_empty(
    trusted_proxies: TrustedProxies,
) -> None:
    request = RequestFactory().get("/")
    del request.META["REMOTE_ADDR"]

    with trusted_proxies(0):
        assert get_client_ip(request) == ""
