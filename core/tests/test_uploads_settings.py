from __future__ import annotations

import json
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.conf import settings
from django.test import Client

from core.tests.accounts import token_for
from core.tests.production_settings import load_settings

if TYPE_CHECKING:
    from apps.users.models import User

# rw-r--r-- for files, rwxr-xr-x for directories: readable by the host nginx user.
FILE_MODE = 0o644
DIRECTORY_MODE = 0o755
# Django's default, which docs/files.md#limits-and-content-type keeps.
BODY_LIMIT = 2_621_440


def test_upload_permissions_do_not_depend_on_the_umask() -> None:
    assert settings.FILE_UPLOAD_PERMISSIONS == FILE_MODE
    assert settings.FILE_UPLOAD_DIRECTORY_PERMISSIONS == DIRECTORY_MODE


@pytest.mark.parametrize(
    ("env_value", "expected"),
    [(None, "/media/"), ("https://media.example.org/", "https://media.example.org/")],
)
def test_media_url_comes_from_env(env_value: str | None, expected: str) -> None:
    base = load_settings(
        "config.settings.base",
        "MEDIA_URL",
        env={"DJANGO_MEDIA_URL": env_value},
    )

    assert base["MEDIA_URL"] == expected


def _json_body_of(size: int) -> str:
    frame = json.dumps({"name": ""})
    return json.dumps({"name": "x" * (size - len(frame))})


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("size", "status"),
    [
        (BODY_LIMIT, HTTPStatus.UNPROCESSABLE_ENTITY),
        (BODY_LIMIT + 1, HTTPStatus.BAD_REQUEST),
    ],
    ids=["at the limit: read, then refused as a value", "one byte over: not read"],
)
def test_json_body_over_2_5_mib_is_a_400_before_it_is_read(
    user: User, size: int, status: HTTPStatus
) -> None:
    client = Client(
        raise_request_exception=False, headers={"X-Session-Token": token_for(user)}
    )
    body = _json_body_of(size)
    assert len(body) == size

    response = client.patch(
        f"/api/v1/users/{user.public_id}/",
        data=body,
        content_type="application/json",
    )

    assert response.status_code == status
