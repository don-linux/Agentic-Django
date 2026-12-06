"""Input schemas refuse unknown fields; output schemas do not use extra=forbid."""

from __future__ import annotations

import pytest

from apps.users.api.views import UserOut
from apps.users.tests.factories import UserFactory


@pytest.mark.django_db
def test_an_output_schema_reads_a_model_that_has_more_attributes() -> None:
    # extra='forbid' on output breaks Ninja resolve_* (ninja/schema.py): the
    # model carries every column, the schema publishes three fields.
    user = UserFactory.create()
    assert UserOut.from_orm(user).model_dump() == {
        "id": user.public_id,
        "name": user.name,
        "url": f"/api/v1/users/{user.public_id}/",
    }
