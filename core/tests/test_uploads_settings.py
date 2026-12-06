from __future__ import annotations

import json
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.urls import reverse

from core.tests.accounts import token_for
from core.tests.production_settings import load_settings

if TYPE_CHECKING:
    from apps.users.models import User

# rw-r--r-- for files, rwxr-xr-x for directories: readable by the host nginx user.
FILE_MODE = 0o644
DIRECTORY_MODE = 0o755
# Django's defaults, which docs/files.md#limits-and-content-type keeps.
BODY_LIMIT = 2_621_440
FILES_LIMIT = 100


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
    ("size", "code"),
    [
        (BODY_LIMIT, "validation_error"),
        (BODY_LIMIT + 1, "bad_request"),
    ],
    ids=["at the limit: read, then refused as a value", "one byte over: not read"],
)
def test_json_body_over_2_5_mib_is_a_json_400_before_it_is_read(
    user: User, size: int, code: str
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

    assert response.status_code == HTTPStatus.BAD_REQUEST
    assert response.json()["code"] == code


def _form_with_files(count: int) -> dict[str, SimpleUploadedFile]:
    return {f"f{n}": SimpleUploadedFile(f"f{n}.txt", b"x") for n in range(count)}


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("files", "status"),
    [(FILES_LIMIT, HTTPStatus.OK), (FILES_LIMIT + 1, HTTPStatus.BAD_REQUEST)],
    ids=["100 files: parsed", "101 files: refused"],
)
def test_a_form_with_more_than_100_files_is_a_400(
    files: int, status: HTTPStatus
) -> None:
    # Any view that reads a form parses its multipart body; the admin login is one
    # an anonymous client reaches.
    client = Client(raise_request_exception=False)

    response = client.post(reverse("admin:login"), _form_with_files(files))

    assert response.status_code == status
