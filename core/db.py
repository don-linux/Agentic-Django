"""
Database errors that a service turns into domain errors.

A service checks a unique value inside its transaction and raises
already_exists before full_clean() (docs/api.md#duplicates). Two requests can
both pass that check; the unique constraint then refuses the second write with
an IntegrityError. conflict_on_duplicate turns that error into the same 409,
for the constraint the service names only: any other IntegrityError is a bug
and stays a 500. No API-framework import here: services call it.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import TYPE_CHECKING

from django.db import IntegrityError
from django.db import transaction
from psycopg.errors import UniqueViolation

from core.exceptions import ConflictError

if TYPE_CHECKING:
    from collections.abc import Generator


@contextmanager
def conflict_on_duplicate(
    *, constraint: str, field: str, message: str
) -> Generator[None]:
    """
    Raise 409 already_exists, with `field` in `extra`, when the block's write
    breaks the unique constraint named `constraint`.

    The block runs in a savepoint (transaction.atomic): its writes roll back
    with it, and the transaction around it stays usable. Django sets the
    driver's error as the IntegrityError's __cause__ (Django's database
    exceptions reference), and psycopg names the broken constraint in
    diag.constraint_name.
    """
    try:
        with transaction.atomic():
            yield
    except IntegrityError as error:
        cause = error.__cause__
        if (
            isinstance(cause, UniqueViolation)
            and cause.diag.constraint_name == constraint
        ):
            raise ConflictError(
                message, code="already_exists", extra={"field": field}
            ) from error
        raise
