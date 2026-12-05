"""Input schemas refuse unknown fields; output schemas do not use extra=forbid."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from apps.users.api.views import UserOut
from apps.users.api.views import UserUpdateIn
from apps.users.tests.factories import UserFactory


@pytest.mark.django_db
def test_an_output_schema_reads_a_model_that_has_more_attributes() -> None:
    # extra='forbid' on output breaks Ninja resolve_* (ninja/schema.py): the
    # model carries every column, the schema publishes three fields.
    user = UserFactory()
    assert UserOut.from_orm(user).model_dump() == {
        "id": user.public_id,
        "name": user.name,
        "url": f"/api/v1/users/{user.public_id}/",
    }


def test_user_update_in_forbids_the_read_only_id_and_url() -> None:
    with pytest.raises(ValidationError) as excinfo:
        UserUpdateIn.model_validate({"name": "Ada", "id": "x", "url": "/"})
    errors = excinfo.value.errors()
    assert {error["loc"] for error in errors} == {("id",), ("url",)}
    assert {error["type"] for error in errors} == {"extra_forbidden"}


@pytest.mark.django_db
def test_user_url_without_a_request_is_relative() -> None:
    user = UserFactory()
    assert UserOut.resolve_url(user) == f"/api/v1/users/{user.public_id}/"
