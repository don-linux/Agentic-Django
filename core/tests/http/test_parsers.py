"""A JSON body the API does not take: nested too deeply, or after a byte order mark."""

from __future__ import annotations

from http import HTTPStatus
from typing import TYPE_CHECKING

from core.tests.payloads import NESTED_TOO_DEEPLY

if TYPE_CHECKING:
    from django.test import Client


def test_patch_me_with_json_nested_too_deeply_is_400(
    user_client: Client,
) -> None:
    user_client.raise_request_exception = False

    response = user_client.patch(
        "/api/v1/users/me/", NESTED_TOO_DEEPLY, content_type="application/json"
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["code"] == "parse_error"


def test_a_json_body_after_a_byte_order_mark_is_400(user_client: Client) -> None:
    # RFC 8259 section 8.1: a JSON text has no BOM; a parser may ignore one, and
    # this one refuses it as malformed rather than guess the encoding.
    response = user_client.patch(
        "/api/v1/users/me/",
        b'\xef\xbb\xbf{"name": "Ada"}',
        content_type="application/json",
    )

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["code"] == "parse_error"
