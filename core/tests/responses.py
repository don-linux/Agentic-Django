"""The type of a django.test.Client response, as the tests read it."""

from __future__ import annotations

from typing import TYPE_CHECKING
from typing import Any
from typing import Protocol

if TYPE_CHECKING:
    from django.http.response import ResponseHeaders
    from django.test.utils import ContextList


class ClientResponse(Protocol):
    """
    What a test reads from a Client response.

    django-stubs gives the response a private class, so helpers that take one
    name this protocol instead. json() is a JSON object: a helper that takes a
    response reads an object body.
    """

    @property
    def status_code(self) -> int: ...

    @property
    def content(self) -> bytes: ...

    @property
    def headers(self) -> ResponseHeaders: ...

    @property
    def context(self) -> ContextList | dict[str, Any]: ...

    def __getitem__(self, header: str) -> str: ...

    def json(self) -> dict[str, Any]: ...
