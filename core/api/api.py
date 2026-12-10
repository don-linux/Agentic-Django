"""The project NinjaAPI instance, mounted at /api/v1/, and the factory it comes from."""

from __future__ import annotations

from typing import TYPE_CHECKING
from typing import NotRequired
from typing import TypedDict
from typing import Unpack
from typing import override

from django.conf import settings
from django.urls import register_converter
from ninja import NinjaAPI
from ninja.renderers import JSONRenderer

from core.api.auth import API_AUTH
from core.api.auth import staff_docs_required
from core.api.converters import PublicIdConverter
from core.api.exceptions import register_exception_handlers
from core.api.parsers import JSONParser
from core.api.throttling import AnonThrottle
from core.api.throttling import UserThrottle
from core.errors import COMPACT_JSON

if TYPE_CHECKING:
    from collections.abc import Callable
    from collections.abc import Sequence

    from django.http import HttpRequest
    from django.http import HttpResponse
    from ninja.throttling import BaseThrottle

# Registered once per process, here, before a router path uses {public_id:...}.
# register_converter() refuses a name that is already registered, and tests
# reload config.urls, so the URLconf is not the place:
# https://docs.djangoproject.com/en/6.1/releases/6.0/ (removed features) and
# https://docs.djangoproject.com/en/6.1/topics/http/urls/#registering-custom-path-converters
register_converter(PublicIdConverter, "public_id")


class CompactJSONRenderer(JSONRenderer):
    """Compact JSON in UTF-8: no spaces after separators, no \\u escapes (RFC 8259,
    section 8.1, makes UTF-8 the encoding). Smaller bodies; see
    docs/DECISIONS.md#api-contract.

    No NaN or Infinity either (RFC 8259, section 6): json.dumps would write
    them as bare tokens, which no JSON parser accepts, so a non-finite float
    is a 500 instead of a body the client cannot read."""

    json_dumps_params = COMPACT_JSON


class ContractAPI(NinjaAPI):
    """Content-Type application/json without a charset parameter, which RFC 8259
    (section 11) does not define for JSON. See docs/DECISIONS.md#api-contract."""

    @override
    def get_content_type(self) -> str:
        return self.renderer.media_type or "application/json"


class DocsOptions(TypedDict):
    """The NinjaAPI keyword arguments only the project API sets."""

    title: NotRequired[str]
    description: NotRequired[str]
    version: NotRequired[str]
    openapi_url: NotRequired[str | None]
    docs_url: NotRequired[str | None]
    docs_decorator: NotRequired[
        Callable[[Callable[..., HttpResponse]], Callable[..., HttpResponse]]
    ]
    servers: NotRequired[list[dict[str, str]]]


def build_api(
    *,
    urls_namespace: str,
    auth: Sequence[Callable[[HttpRequest], object]] | None,
    throttle: list[BaseThrottle],
    **options: Unpack[DocsOptions],
) -> ContractAPI:
    """
    A ContractAPI with the project's parser, renderer and exception handlers.

    The project API comes from here, and so does every API a test builds, so a
    test sees the same parsing, rendering and error bodies as a client.
    `options` are NinjaAPI's other keyword arguments.
    """
    built = ContractAPI(
        urls_namespace=urls_namespace,
        auth=auth,
        throttle=throttle,
        parser=JSONParser(),
        renderer=CompactJSONRenderer(),
        **options,
    )
    register_exception_handlers(built)
    return built


api = build_api(
    urls_namespace="api",
    auth=API_AUTH,
    throttle=[AnonThrottle(), UserThrottle()],
    title=settings.NINJA_TITLE,
    description=settings.NINJA_DESCRIPTION,
    version=settings.NINJA_VERSION,
    # Ninja's own schema (JSON) and Swagger views, staff-only through the
    # documented docs_decorator (docs/DECISIONS.md#api-contract); no Swagger page in
    # production.
    openapi_url="/schema/",
    docs_url=settings.API_DOCS_URL,
    docs_decorator=staff_docs_required,
    servers=settings.NINJA_SERVERS,
)
