from __future__ import annotations

import importlib.util

import pytest
from django.core.files.storage import storages

from core.tests.production_settings import SettingsRefusedError
from core.tests.production_settings import load_production_settings

S3_ENV = {
    "DJANGO_STORAGE_BACKEND": "s3",
    "DJANGO_AWS_STORAGE_BUCKET_NAME": "media-bucket",
    "DJANGO_AWS_S3_REGION_NAME": "us-east-1",
    "DJANGO_AWS_S3_CUSTOM_DOMAIN": "cdn.example.invalid",
}
S3 = "storages.backends.s3.S3Storage"


def _storages(env: dict[str, str] | None = None) -> dict:
    return load_production_settings("STORAGES", env=env)["STORAGES"]


def test_the_private_folder_is_next_to_the_public_one() -> None:
    configured = _storages({"DJANGO_MEDIA_ROOT": "/app/uploads/public"})

    # nginx serves uploads/public, and nothing else of the folder. No other user of
    # the host reads the rest.
    assert configured["private"]["OPTIONS"] == {
        "location": "/app/uploads/private",
        "file_permissions_mode": 0o600,
        "directory_permissions_mode": 0o700,
    }
    assert S3 not in {storage["BACKEND"] for storage in configured.values()}
    assert configured["staticfiles"]["BACKEND"].startswith("whitenoise.")


def test_s3_backend_is_selected_by_environment() -> None:
    configured = _storages(S3_ENV)
    bucket = {
        "bucket_name": "media-bucket",
        "region_name": "us-east-1",
        "endpoint_url": None,
        "file_overwrite": False,
        "default_acl": None,
        "signature_version": "s3v4",
    }

    assert configured["default"] == {
        "BACKEND": S3,
        "OPTIONS": {
            **bucket,
            "location": "public",
            "querystring_auth": False,
            "custom_domain": "cdn.example.invalid",
        },
    }
    # Its URLs are signed: the bucket policy opens only public/.
    assert configured["private"] == {
        "BACKEND": S3,
        "OPTIONS": {**bucket, "location": "private"},
    }
    assert configured["staticfiles"]["BACKEND"].startswith("whitenoise.")


def test_unknown_storage_backend_is_refused() -> None:
    with pytest.raises(SettingsRefusedError) as excinfo:
        _storages({"DJANGO_STORAGE_BACKEND": "gcs"})

    stderr = excinfo.value.stderr
    assert "DJANGO_STORAGE_BACKEND: Input should be 'local' or 's3'" in stderr
    # The message names the variable, never its value.
    assert "gcs" not in stderr


def test_s3_without_a_bucket_is_refused() -> None:
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_production_settings(
            "STORAGES", env={**S3_ENV, "DJANGO_AWS_STORAGE_BUCKET_NAME": None}
        )

    assert (
        "Set the DJANGO_AWS_STORAGE_BUCKET_NAME environment variable."
        in excinfo.value.stderr
    )


def test_s3_without_the_image_extra_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(importlib.util, "find_spec", lambda _name: None)

    with pytest.raises(SettingsRefusedError, match="DOCKER_PROD_UV_EXTRAS=s3"):
        load_production_settings(env=S3_ENV)


def test_s3_addresses_a_public_file_without_a_signature() -> None:
    # S3Storage refuses an option it does not know only when it is built.
    storage = storages.create_storage(_storages(S3_ENV)["default"])

    assert storage.url("a.txt") == "https://cdn.example.invalid/public/a.txt"
