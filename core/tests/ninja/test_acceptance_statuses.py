"""The conformance test accepts 410 and 412 only where the contract can answer them.

schemathesis runs against a test API (acceptance_urls.py) whose operations
always answer 410 or 412, configured as test_openapi_conformance.py is: the
accepted statuses come from the schema the API serves
(core/tests/conformance.py). An operation that cannot answer the status by its
contract fails positive_data_acceptance with ST202.
"""

from __future__ import annotations

from http import HTTPStatus

import pytest
import schemathesis
from django.core.wsgi import get_wsgi_application
from django.test import Client
from hypothesis import find
from hypothesis import settings as hypothesis_settings
from schemathesis.checks import positive_data_acceptance
from schemathesis.errors import FailureGroup

from core.tests.conformance import acceptance_config

# The WSGI handler sends request_started, which closes stale database
# connections: without database access, the first test that a fresh pytest-xdist
# worker runs here fails with "Database access not allowed".
pytestmark = pytest.mark.django_db

SCHEMA_URL = "/api/v1/openapi.json"


@pytest.fixture
def acceptance_schema(settings):
    settings.ROOT_URLCONF = "core.tests.ninja.acceptance_urls"
    # schemathesis sends its requests with the Host header "localhost".
    settings.ALLOWED_HOSTS = [*settings.ALLOWED_HOSTS, "localhost"]
    served = Client().get(SCHEMA_URL).json()
    config = schemathesis.Config.from_dict(acceptance_config(served))
    return schemathesis.openapi.from_wsgi(
        SCHEMA_URL, get_wsgi_application(), config=config
    )


def _call(schema, path: str, method: str):
    # One generated, schema-valid request: every request gets the same status.
    case = find(
        schema[path][method].as_strategy(),
        lambda _: True,
        settings=hypothesis_settings(database=None),
    )
    return case.call_and_validate(checks=[positive_data_acceptance])


@pytest.mark.parametrize(
    ("path", "method", "status"),
    [
        ("/api/v1/removed/", "GET", HTTPStatus.GONE),
        ("/api/v1/if-match/", "PATCH", HTTPStatus.PRECONDITION_FAILED),
    ],
)
def test_a_status_the_contract_can_answer_is_accepted(
    acceptance_schema, path: str, method: str, status: HTTPStatus
) -> None:
    assert _call(acceptance_schema, path, method).status_code == status


@pytest.mark.parametrize(
    ("path", "method"),
    [("/api/v1/not-deprecated/", "GET"), ("/api/v1/no-if-match/", "PATCH")],
)
def test_a_status_the_contract_cannot_answer_fails_st202(
    acceptance_schema, path: str, method: str
) -> None:
    with pytest.raises(FailureGroup) as excinfo:
        _call(acceptance_schema, path, method)

    assert [failure.code for failure in excinfo.value.exceptions] == ["ST202"]
