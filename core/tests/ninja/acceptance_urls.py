"""
A test API at /api/v1/ whose operations always answer 410, for schemathesis.

One of them can say so in its contract (a deprecated operation that declares
410) and one cannot. test_acceptance_statuses.py checks that the conformance
test's configuration accepts the first and refuses the other
(core/tests/conformance.py).
"""

from __future__ import annotations

from http import HTTPStatus

from django.urls import path
from ninja import Router

from config import urls as project_urls
from core.api.responses import GONE_ERRORS
from core.api.responses import PUBLIC_ERRORS
from core.api.responses import response_docs
from core.exceptions import ApplicationError
from core.tests.ninja.support import make_api

_GONE = {**PUBLIC_ERRORS, **GONE_ERRORS}

router = Router()


def _gone() -> ApplicationError:
    msg = "Removed."
    return ApplicationError(msg, code="gone", status_code=HTTPStatus.GONE)


@router.get(
    "/removed/",
    auth=None,
    response={200: dict[str, bool], **_GONE},
    openapi_extra=response_docs(_GONE),
    deprecated=True,
)
def removed(request) -> dict[str, bool]:
    raise _gone()


@router.get(
    "/not-deprecated/",
    auth=None,
    response={200: dict[str, bool], **_GONE},
    openapi_extra=response_docs(_GONE),
)
def not_deprecated(request) -> dict[str, bool]:
    raise _gone()


api = make_api(throttle=[])
api.add_router("/", router)

# First, so it answers its paths under /api/v1/; the project's routes follow,
# since core.api.negotiation reads the project API's routes from its namespace.
urlpatterns = [path("api/v1/", api.urls), *project_urls.urlpatterns]
handler400 = project_urls.handler400
handler403 = project_urls.handler403
handler404 = project_urls.handler404
handler500 = project_urls.handler500
