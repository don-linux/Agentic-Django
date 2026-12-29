"""
Domain errors raised by services.

No API-framework import here: core.api.exceptions turns these errors into HTTP
responses. See docs/api.md#domain-errors.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import Literal

type RuleStatus = Literal[
    HTTPStatus.CONFLICT, HTTPStatus.FORBIDDEN, HTTPStatus.NOT_FOUND
]


class ApplicationError(Exception):
    """
    A business rule that refuses a valid request, with a stable code for clients.

    `code` is snake_case, `message` is the English `detail`, and `extra` adds
    structured context to the body. It answers 409, 403 for a caller who may not,
    or 404 to hide an object.
    """

    def __init__(
        self,
        message: str,
        *,
        code: str,
        status_code: RuleStatus = HTTPStatus.CONFLICT,
        extra: dict[str, object] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.extra = extra
