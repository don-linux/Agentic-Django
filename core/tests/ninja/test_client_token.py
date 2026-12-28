"""Another server: OAuth client credentials (docs/clients.md#another-server)."""

import re
from http import HTTPStatus
from typing import TYPE_CHECKING

import pytest
from allauth.idp.oidc.adapter import get_adapter
from allauth.idp.oidc.models import Client as OAuthClient
from django.urls import path
from ninja import NinjaAPI

from config.urls import urlpatterns as project_urlpatterns
from core.api.auth import ClientRequest
from core.api.auth import ClientToken
from core.api.exceptions import register_exception_handlers

if TYPE_CHECKING:
    from django.test import Client
    from pytest_django.fixtures import Settings

    from core.tests.responses import ClientResponse

pytestmark = [pytest.mark.django_db, pytest.mark.urls(__name__)]

TOKEN_URL = "/identity/o/api/token"

api = NinjaAPI(urls_namespace="test-client-token")
register_exception_handlers(api)


@api.get("/stock/", auth=ClientToken(scope="stock:read"))
def _stock(request: ClientRequest) -> dict[str, object]:
    return {"client": request.auth.client_id, "user": request.user.is_authenticated}


@api.get("/orders/", auth=ClientToken(scope="orders:write"))
def _orders(request: ClientRequest) -> None:
    return None


urlpatterns = [path("machine/", api.urls), *project_urlpatterns]


@pytest.fixture
def erp(settings: Settings) -> tuple[str, str]:
    """The id and secret of a client that may read the stock."""
    settings.IDP_OIDC_SCOPE_CHOICES = ["stock:read", "orders:write"]
    secret = get_adapter().generate_client_secret()
    client = OAuthClient(
        name="ERP",
        scopes="stock:read",
        default_scopes="stock:read",
        grant_types=OAuthClient.GrantType.CLIENT_CREDENTIALS,
    )
    client.set_secret(secret)
    client.save()
    return client.pk, secret


def _sign_in(client: Client, client_id: str, secret: str) -> ClientResponse:
    return client.post(
        TOKEN_URL,
        {
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": secret,
        },
    )


def test_a_server_reaches_only_what_its_scope_opens(
    client: Client, erp: tuple[str, str]
) -> None:
    client_id, secret = erp
    token = _sign_in(client, client_id, secret).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    stock = client.get("/machine/stock/", headers=headers)

    assert stock.json() == {"client": client_id, "user": False}
    for url in ("/machine/orders/", "/api/v1/users/me/"):
        refused = client.get(url, headers=headers)
        assert refused.status_code == HTTPStatus.UNAUTHORIZED


def test_a_wrong_secret_gets_no_token(client: Client, erp: tuple[str, str]) -> None:
    response = _sign_in(client, erp[0], "wrong")

    assert response.status_code == HTTPStatus.UNAUTHORIZED
    assert response.json() == {"error": "invalid_client"}


def test_a_generated_secret_needs_no_escaping() -> None:
    assert re.fullmatch(r"[A-Za-z0-9_-]{43}", get_adapter().generate_client_secret())


def test_deleting_the_client_ends_its_tokens(
    client: Client, erp: tuple[str, str]
) -> None:
    token = _sign_in(client, *erp).json()["access_token"]

    OAuthClient.objects.get(pk=erp[0]).delete()

    response = client.get(
        "/machine/stock/", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == HTTPStatus.UNAUTHORIZED


@pytest.mark.parametrize("page", ["authorize", "device", "logout"])
def test_the_pages_for_people_are_not_mounted(client: Client, page: str) -> None:
    assert client.get(f"/identity/o/{page}").status_code == HTTPStatus.NOT_FOUND


def test_the_schema_publishes_a_bearer_token() -> None:
    schemes = api.get_openapi_schema()["components"]["securitySchemes"]

    assert schemes["ClientToken"]["type"] == "http"
    assert schemes["ClientToken"]["scheme"] == "bearer"
