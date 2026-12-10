"""
The schemathesis settings the conformance test changes or pins.

schemathesis's positive_data_acceptance check accepts 2xx, 3xx, 401, 403, 404,
409, 429 and 5xx for a valid request: statuses that depend on who asks and on
the stored data. ACCEPTANCE writes that default out. See
docs/api.md#contract-conformance and schemathesis's configuration reference
(checks.<check>.expected-statuses).
"""

from __future__ import annotations

from typing import Any

# The generation settings that differ from schemathesis's defaults. The
# contract-conformance section of docs/api.md names each one, and a test checks it.
GENERATION: dict[str, bool] = {
    # The test sends a real session token; generated credentials would only be
    # noise. ignored_auth still probes without it.
    "with-security-parameters": False,
    # PostgreSQL text cannot store NUL, so the API refuses \x00 in a string
    # (null_characters_not_allowed). schemathesis documents this switch for
    # servers and drivers that reject NUL bytes; a pattern in the schema instead
    # would be an oasdiff ERR (request-property-pattern-added). See
    # docs/DECISIONS.md#api-contract.
    "allow-x00": False,
}

# schemathesis 4.34's default for positive_data_acceptance, written out so an
# upgrade that changes it does not change what the test accepts.
ACCEPTANCE: dict[str, Any] = {
    "checks": {
        "positive_data_acceptance": {
            "expected-statuses": [
                "2xx",
                "3xx",
                "401",
                "403",
                "404",
                "409",
                "429",
                "5xx",
            ]
        }
    }
}
