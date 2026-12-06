"""Every PATCH body is required, with one field or more (PatchSchema).

A PATCH that changes nothing is a client error: a missing body is Pydantic's
missing and {} is Pydantic's too_short, and the contract publishes
requestBody.required: true and minProperties: 1.
"""

from __future__ import annotations

_REF_PREFIX = "#/components/schemas/"
