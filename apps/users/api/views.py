"""User API: list, detail, and me (GET, and PATCH of the fields sent)."""

from __future__ import annotations

from typing import TYPE_CHECKING
from typing import Annotated
from typing import Final
from uuid import UUID

from django.http import HttpRequest
from django.urls import reverse
from ninja import Router
from ninja.pagination import paginate
from pydantic import Field
from pydantic import WithJsonSchema
from pydantic import field_validator
from pydantic_core import PydanticKnownError

from apps.users.models import User
from apps.users.selectors import user_list
from apps.users.selectors import user_visible
from apps.users.services import user_update
from core.api.auth import request_user
from core.api.pagination import PageNumberPagination
from core.api.responses import LIST_ERRORS
from core.api.responses import LOOKUP_ERRORS
from core.api.responses import READ_ERRORS
from core.api.responses import WRITE_ERRORS
from core.api.responses import response_docs
from core.api.schemas import BaseSchema
from core.api.schemas import PatchSchema
from core.api.schemas import PublicIdPath

if TYPE_CHECKING:
    from django.db.models import QuerySet

router = Router(tags=["users"])


# Pydantic's own error for a None sent to a str field, raised as a known error
# so Pydantic writes the message
# (https://docs.pydantic.dev/latest/errors/validation_errors/#string_type).
_STRING_TYPE: Final = "string_type"
# Shown by Swagger UI and sent by schemathesis's examples phase, so it must be
# valid (docs/api.md#related-objects-enums-and-other-types).
NAME_EXAMPLE: Final = "Ada Lovelace"


class UserOut(BaseSchema):
    id: UUID = Field(json_schema_extra={"readOnly": True})
    name: str = Field(max_length=255, examples=[NAME_EXAMPLE])
    url: str = Field(json_schema_extra={"format": "uri", "readOnly": True})

    @staticmethod
    def resolve_id(obj: User) -> UUID:
        return obj.public_id

    @staticmethod
    def resolve_url(obj: User, context: dict[str, object] | None = None) -> str:
        request = (context or {}).get("request")
        # build_absolute_uri() only adds the host.
        path = reverse("api:users_get", kwargs={"id": obj.public_id})
        if isinstance(request, HttpRequest):
            return request.build_absolute_uri(path)
        return path


class UserUpdateIn(PatchSchema):
    # Optional but not nullable: an omitted name stays unset, and null gets the
    # string_type error Pydantic gives a str field (reject_null), so
    # the published request schema must not offer it. WithJsonSchema only
    # changes the schema; SkipJsonSchema[None] would turn the Optional into a
    # union and nest its errors under name.str / name.none. Pydantic's MISSING
    # default would say this natively, but Ninja 1.8.0 cannot publish it
    # (NinjaGenerateJsonSchema.default_schema encodes every non-None default):
    # vitalik/django-ninja#1655, tracked in docs/typing.md#tracked-upstream.
    name: Annotated[
        str | None,
        WithJsonSchema(
            {"type": "string", "maxLength": 255, "examples": [NAME_EXAMPLE]}
        ),
    ] = Field(default=None, max_length=255)

    @field_validator("name", mode="before")
    @classmethod
    def reject_null(cls, value: object) -> object:
        if value is None:
            raise PydanticKnownError(_STRING_TYPE)
        return value


@router.get(
    "/",
    response={200: list[UserOut], **LIST_ERRORS},
    openapi_extra=response_docs(LIST_ERRORS),
    operation_id="users_list",
    summary="List users",
)
@paginate(PageNumberPagination)
def users_list(request: HttpRequest) -> QuerySet[User]:
    return user_list(user=request_user(request, User))


@router.get(
    "/me/",
    response={200: UserOut, **READ_ERRORS},
    openapi_extra=response_docs(READ_ERRORS),
    operation_id="users_me_get",
    summary="Get the current user",
)
def users_me_get(request: HttpRequest) -> User:
    return request_user(request, User)


@router.patch(
    "/me/",
    response={200: UserOut, **WRITE_ERRORS},
    openapi_extra=response_docs(WRITE_ERRORS),
    operation_id="users_me_update",
    summary="Update the current user",
)
def users_me_update(request: HttpRequest, body: UserUpdateIn) -> User:
    return user_update(
        user=request_user(request, User), **body.model_dump(exclude_unset=True)
    )


@router.get(
    "/{public_id:id}/",
    response={200: UserOut, **LOOKUP_ERRORS},
    openapi_extra=response_docs(LOOKUP_ERRORS),
    operation_id="users_get",
    summary="Get a user",
)
def users_get(request: HttpRequest, user_id: PublicIdPath) -> User:
    return user_visible(user=request_user(request, User), public_id=user_id)


@router.patch(
    "/{public_id:id}/",
    response={200: UserOut, **LOOKUP_ERRORS, **WRITE_ERRORS},
    openapi_extra=response_docs({**LOOKUP_ERRORS, **WRITE_ERRORS}),
    operation_id="users_update",
    summary="Update a user",
)
def users_update(
    request: HttpRequest,
    user_id: PublicIdPath,
    body: UserUpdateIn,
) -> User:
    user = user_visible(user=request_user(request, User), public_id=user_id)
    return user_update(user=user, **body.model_dump(exclude_unset=True))
