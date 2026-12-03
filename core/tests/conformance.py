"""
The statuses the contract lets a schema-valid request get, operation by operation.

schemathesis's positive_data_acceptance check accepts 2xx, 3xx, 401, 403, 404,
409, 429 and 5xx for a valid request: statuses that depend on who asks and on
the stored data. Two more depend on the operation (ADR 0025): 410 for a
deprecated operation that declares it, past its sunset, and 412 for one that
takes If-Match. Each such operation gets them in its own [[operations]] block,
read from the schema the API serves, so an operation that answers 410 or 412
without saying so in its contract fails ST202. See
docs/api.md#contract-conformance and schemathesis's configuration reference
(operations, checks.<check>.expected-statuses).
"""

from __future__ import annotations

from typing import TYPE_CHECKING
from typing import Any

if TYPE_CHECKING:
    from collections.abc import Mapping

# The generation settings that differ from schemathesis's defaults. The
# contract-conformance section of docs/api.md names each one, and a test checks it.
GENERATION: dict[str, bool] = {
    # The test sends a real session token; generated credentials would only be
    # noise. ignored_auth still probes without it.
    "with-security-parameters": False,
    # PostgreSQL text cannot store NUL, so the API refuses \x00 in a string
    # (null_characters_not_allowed). schemathesis documents this switch for
    # servers and drivers that reject NUL bytes; a pattern in the schema instead
    # would be an oasdiff ERR (request-property-pattern-added). See ADR 0018.
    "allow-x00": False,
}

# schemathesis 4.34's default for positive_data_acceptance, written out so an
# upgrade that changes it does not change what the test accepts.
ACCEPTED_STATUSES: tuple[str, ...] = (
    "2xx",
    "3xx",
    "401",
    "403",
    "404",
    "409",
    "429",
    "5xx",
)
# The keys of an OpenAPI path item that are operations (OpenAPI 3.1, 4.8.9).
_METHODS = frozenset(
    {"get", "put", "post", "delete", "options", "head", "patch", "trace"}
)


def accepted_statuses(operation: Mapping[str, Any]) -> list[str]:
    """The statuses a valid request to this operation may get."""
    statuses = list(ACCEPTED_STATUSES)
    declared = {str(status) for status in operation.get("responses", {})}
    if operation.get("deprecated") and "410" in declared:
        statuses.append("410")
    if any(
        parameter.get("in") == "header"
        and parameter.get("name", "").lower() == "if-match"
        for parameter in operation.get("parameters", [])
    ):
        statuses.append("412")
    return statuses


def operation_checks(schema: Mapping[str, Any]) -> list[dict[str, Any]]:
    """One [[operations]] block for each operation that may also answer 410 or 412."""
    blocks: list[dict[str, Any]] = []
    for item in schema["paths"].values():
        for method, operation in item.items():
            if method not in _METHODS:
                continue
            statuses = accepted_statuses(operation)
            if len(statuses) > len(ACCEPTED_STATUSES):
                blocks.append(
                    {
                        "include-operation-id": operation["operationId"],
                        "checks": {
                            "positive_data_acceptance": {"expected-statuses": statuses}
                        },
                    }
                )
    return blocks


def acceptance_config(schema: Mapping[str, Any]) -> dict[str, Any]:
    """The checks and operations sections of a schemathesis config for `schema`."""
    return {
        "checks": {
            "positive_data_acceptance": {"expected-statuses": list(ACCEPTED_STATUSES)}
        },
        "operations": operation_checks(schema),
    }
