"""
A test API at /api/v1/ whose operations always answer 410 or 412, for schemathesis.

Two of them can say so in their contract (a deprecated operation that declares
410, an operation that takes If-Match) and two cannot.
test_acceptance_statuses.py checks that the conformance test's configuration
accepts the first two and refuses the others (core/tests/conformance.py).
"""

from __future__ import annotations

from http import HTTPStatus

from django.urls import path
from ninja import HeaderEx
from ninja import P
from ninja import Router

from config import urls as project_urls
from core.api.responses import GONE_ERRORS
from core.api.responses import PRECONDITION_ERRORS
from core.api.responses import PUBLIC_ERRORS
from core.api.responses import WRITE_ERRORS
from core.api.responses import response_docs
from core.exceptions import ApplicationError
from core.tests.ninja.support import make_api

_GONE = {**PUBLIC_ERRORS, **GONE_ERRORS}
_PRECONDITION = {**PUBLIC_ERRORS, **WRITE_ERRORS, **PRECONDITION_ERRORS}

# The required header core.api.schemas.IfMatch declares, bound here at run time:
# Ninja reads the annotation when the operation is registered.
IfMatchHeader = HeaderEx[str, P(alias="If-Match")]

router = Router()


def _gone() -> ApplicationError:
    msg = "Removed."
    return ApplicationError(msg, code="gone", status_code=HTTPStatus.GONE)


def _stale() -> ApplicationError:
    msg = "The resource changed since you read it."
    return ApplicationError(
        msg, code="precondition_failed", status_code=HTTPStatus.PRECONDITION_FAILED
    )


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


@router.patch(
    "/if-match/",
    auth=None,
    response={200: dict[str, bool], **_PRECONDITION},
    openapi_extra=response_docs(_PRECONDITION, etag=True),
)
def if_match(request, if_match: IfMatchHeader) -> dict[str, bool]:
    # If-Match is required in the contract; no version is current here.
    raise _stale()


@router.patch(
    "/no-if-match/",
    auth=None,
    response={200: dict[str, bool], **_PRECONDITION},
    openapi_extra=response_docs(_PRECONDITION),
)
def no_if_match(request) -> dict[str, bool]:
    raise _stale()


api = make_api(throttle=[])
api.add_router("/", router)

# First, so it answers its paths under /api/v1/; the project's routes follow,
# since core.api.negotiation reads the project API's routes from its namespace.
urlpatterns = [path("api/v1/", api.urls), *project_urls.urlpatterns]
handler400 = project_urls.handler400
handler403 = project_urls.handler403
handler404 = project_urls.handler404
handler500 = project_urls.handler500
