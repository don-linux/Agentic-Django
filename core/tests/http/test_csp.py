from __future__ import annotations

import re
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.urls import reverse

from core.tests.html_checks import INLINE_SCRIPT

if TYPE_CHECKING:
    from django.http import HttpResponseBase
    from django.test import Client

    from apps.users.models import User

pytestmark = pytest.mark.django_db


def _policy(response: HttpResponseBase) -> dict[str, str]:
    header = response.headers["Content-Security-Policy"]
    return dict(part.strip().split(" ", 1) for part in header.split(";"))


def test_admin_login_is_served_with_the_policy(client: Client) -> None:
    response = client.get(reverse("admin:login"))

    assert response.status_code == HTTPStatus.OK
    policy = _policy(response)
    assert policy["default-src"] == "'self'"
    assert policy["script-src"] == "'self'"
    # Swagger UI's stylesheet draws its icons from data: URIs.
    assert policy["img-src"] == "'self' data:"
    assert policy["object-src"] == "'none'"
    assert policy["base-uri"] == "'none'"
    assert policy["form-action"] == "'self'"
    assert policy["frame-ancestors"] == "'none'"


def test_swagger_init_script_is_a_static_file(admin_client: Client) -> None:
    # The docs page loads Swagger UI's init code from a static file and keeps its
    # settings in a JSON data block, so script-src 'self' needs no inline script.
    # Outside production only: production serves no Swagger page
    # (docs/DECISIONS.md#api-contract).
    response = admin_client.get("/api/v1/docs/")
    html = response.content.decode()

    assert response.status_code == HTTPStatus.OK
    assert '<script src="/static/ninja/swagger-ui-init.js">' in html
    assert '<script type="application/json" id="swagger-settings">' in html
    assert INLINE_SCRIPT.search(html) is None
    assert _policy(response)["script-src"] == "'self'"


def test_admin_pages_run_no_inline_script(admin_client: Client, user: User) -> None:
    for name, args in (
        ("admin:index", ()),
        ("admin:users_user_changelist", ()),
        ("admin:users_user_change", (user.pk,)),
    ):
        response = admin_client.get(reverse(name, args=args))

        assert response.status_code == HTTPStatus.OK, name
        assert INLINE_SCRIPT.search(response.content.decode()) is None, name


_STYLE_TAG = re.compile(
    r"<style\b[^>]*>|<link\b[^>]*\brel=\"stylesheet\"[^>]*>", re.IGNORECASE
)
_NONCE = re.compile(r"'nonce-([^']+)'")
_STYLE_ATTRIBUTE = re.compile(r"<[a-z][^>]*\sstyle=", re.IGNORECASE)


def test_admin_styles_load_only_with_the_request_nonce(
    admin_client: Client, user: User
) -> None:
    # No 'unsafe-inline': a browser applies a <style> or stylesheet <link> only if
    # it carries the nonce of this response, and refuses every style attribute.
    for name, args in (
        ("admin:index", ()),
        ("admin:users_user_changelist", ()),
        ("admin:users_user_change", (user.pk,)),
        ("admin:users_user_add", ()),
        ("admin:auth_group_add", ()),
    ):
        response = admin_client.get(reverse(name, args=args))
        html = response.content.decode()

        assert response.status_code == HTTPStatus.OK, name
        style_src = _policy(response)["style-src"]
        found = _NONCE.search(style_src)
        assert found is not None, name
        nonce = found.group(1)
        assert style_src == f"'self' 'nonce-{nonce}'", name
        tags = _STYLE_TAG.findall(html)
        assert tags, name
        assert all(f'nonce="{nonce}"' in tag for tag in tags), name
        assert _STYLE_ATTRIBUTE.search(html) is None, name
