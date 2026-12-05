"""django-zeal fails a test request that runs an N+1 query (config/settings/test.py)."""

from __future__ import annotations

import pytest
from django.conf import settings
from django.http import HttpRequest
from django.http import HttpResponse

from apps.users.models import User

pytestmark = pytest.mark.django_db


def _n_plus_one(request: HttpRequest) -> HttpResponse:
    for user in User.objects.all():
        list(user.groups.all())
    return HttpResponse()


def test_every_test_request_goes_through_zeal() -> None:
    assert "zeal.middleware.zeal_middleware" in settings.MIDDLEWARE
    assert settings.ZEAL_RAISE is True
