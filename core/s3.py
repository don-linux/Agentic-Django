"""The storage of config/settings/production.py with DJANGO_STORAGE_BACKEND=s3."""

from __future__ import annotations

import mimetypes
from typing import override

from storages.backends import s3


class S3Storage(s3.S3Storage):
    # An option of django-storages, which sets it on the instance.
    object_parameters: dict[str, str]

    @override
    def get_object_parameters(self, name: str) -> dict[str, str]:
        # django-storages would store the type that the client sent, and the bucket
        # would serve a picture.png to a browser as the page it holds.
        content_type, _ = mimetypes.guess_type(name)
        return {
            **self.object_parameters,
            "ContentType": content_type or self.default_content_type,
        }
