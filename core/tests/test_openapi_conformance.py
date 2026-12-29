"""
The API checked against its own OpenAPI contract, with generated requests.

schemathesis reads the schema the API publishes, which scripts/check.sh keeps
identical to docs/openapi.json. It sends every operation positive and negative
requests through the WSGI application in this process.
Each response must match the contract:

- no server error;
- a declared status code, content type, headers and body;
- authentication enforced.

A new endpoint is covered as soon as it is in the schema; a new detail route also
adds its factory to OWNED_IDS. A failure prints the curl command that reproduces it.
See docs/api.md#contract-conformance.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
import schemathesis
from hypothesis import HealthCheck
from hypothesis import settings as hypothesis_settings

from apps.users.models import User
from config.api import api
from config.wsgi import application
from core.tests.accounts import client_token, session_token

if TYPE_CHECKING:
    from collections.abc import Callable

    from pytest_django.fixtures import Settings
    from schemathesis import Case
    from schemathesis.schemas import BaseSchema

CALLER = "conformance@example.com"
# For each path parameter, a factory that returns the id of an object the caller
# can see. Half of the requests use it, the rest an unknown id (a 404). Add your
# resources here, or their detail routes are only ever tested as a 404.
OWNED_IDS: dict[str, Callable[[User], str]] = {
    "user_id": lambda caller: str(caller.public_id),
}
# Generated requests per operation, on top of the edge cases schemathesis always
# sends. They are the same on every run until Hypothesis or schemathesis changes.
EXAMPLES_PER_OPERATION = 50


@pytest.fixture
def credentials(transactional_db: None, settings: Settings) -> dict[str, str]:
    """The headers of a signed-in user, and of a server with every scope."""
    # transactional_db: the WSGI handler sends request_started, which closes the
    # connection of a test that runs inside a transaction.
    headers = {"X-Session-Token": session_token(CALLER)}
    if scopes := settings.IDP_OIDC_SCOPE_CHOICES:
        headers["Authorization"] = f"Bearer {client_token(*scopes)}"
    return headers


@pytest.fixture
def api_schema(credentials: dict[str, str], settings: Settings) -> BaseSchema:
    caller = User.objects.get(email=CALLER)
    # schemathesis sends its requests with the Host header "localhost".
    settings.ALLOWED_HOSTS = [*settings.ALLOWED_HOSTS, "localhost"]
    config = schemathesis.Config.from_dict(
        {
            # Pydantic accepts more than the schema says ("1" for an integer) and
            # full_clean() less (a business rule), so neither is a failure.
            "checks": {
                "negative_data_rejection": {"enabled": False},
                "positive_data_acceptance": {"enabled": False},
            },
            "generation": {
                # The test sends real credentials.
                "with-security-parameters": False,
                # The API refuses NUL, which PostgreSQL text cannot store.
                "allow-x00": False,
            },
            "dictionaries": {
                name: {"values": [factory(caller)]}
                for name, factory in OWNED_IDS.items()
            },
            "parameters": {
                f"path.{name}": {"dictionary": name, "probability": 0.5}
                for name in OWNED_IDS
            },
        }
    )
    schema = schemathesis.openapi.from_dict(api.get_openapi_schema(), config=config)
    schema.app = application
    return schema


def test_every_path_parameter_has_an_owned_id() -> None:
    # Without one, a new detail route only ever answers 404 below and still passes.
    parameters = {
        parameter["name"]
        for path in api.get_openapi_schema()["paths"].values()
        for operation in path.values()
        for parameter in operation.get("parameters", [])
        if parameter["in"] == "path"
    }

    assert parameters
    assert parameters - OWNED_IDS.keys() == set()


schema = schemathesis.pytest.from_fixture("api_schema")


@schema.parametrize()
@hypothesis_settings(
    max_examples=EXAMPLES_PER_OPERATION,
    derandomize=True,
    database=None,
    deadline=None,
    # schemathesis creates the fixtures once for every operation, so a DELETE uses
    # up its object and the routes after it answer 404: their own tests cover them.
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
def test_every_operation_matches_the_contract(
    case: Case, credentials: dict[str, str]
) -> None:
    case.call_and_validate(headers=credentials)
