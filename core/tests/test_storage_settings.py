from __future__ import annotations

import importlib.util
import re
from unittest import mock

import pytest
from django.conf import settings
from django.core.files.storage import storages
from django.core.files.uploadedfile import SimpleUploadedFile

from core.tests.production_settings import (
    SettingsRefusedError,
    load_production_settings,
    run_python,
)

S3_ENV = {
    "DJANGO_STORAGE_BACKEND": "s3",
    "DJANGO_AWS_STORAGE_BUCKET_NAME": "media-bucket",
    "DJANGO_AWS_S3_REGION_NAME": "us-east-1",
    "DJANGO_AWS_S3_CUSTOM_DOMAIN": "cdn.example.invalid",
}
S3 = "core.s3.S3Storage"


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


def test_s3_stores_the_type_of_the_name_not_the_one_the_client_sent() -> None:
    storage = storages.create_storage(_storages(S3_ENV)["default"])
    page = SimpleUploadedFile("a.png", b"<script>", content_type="text/html")

    with (
        mock.patch.object(storage, "exists", return_value=False),
        mock.patch.object(type(storage), "bucket") as bucket,
    ):
        storage.save("a.png", page)

    upload = bucket.Object.return_value.upload_fileobj
    assert upload.call_args.kwargs["ExtraArgs"] == {"ContentType": "image/png"}


def test_s3_gives_up_before_nginx_does() -> None:
    nginx = (settings.BASE_DIR / "docker/prod/nginx.conf.example").read_text()
    limit = re.search(r"proxy_read_timeout (\d+)s;", nginx)
    assert limit is not None

    # In a process of its own: a Config has no JSON form for load_settings.
    waits = run_python(
        "from config.settings.production import AWS_S3_CLIENT_CONFIG as config\n"
        "attempts = config.retries['total_max_attempts']\n"
        "print((config.connect_timeout + config.read_timeout) * attempts)",
        env=S3_ENV,
    )

    assert float(waits.stdout) < float(limit[1])
