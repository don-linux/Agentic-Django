"""User API: list, detail, and me, with the deletion of one's own account."""

from typing import Annotated
from uuid import UUID

from django.contrib.auth import SESSION_KEY
from django.contrib.auth import logout
from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from ninja import Router
from ninja import Schema
from ninja import Status
from ninja.pagination import paginate
from pydantic import Field
from pydantic import StringConstraints

from apps.users.models import User
from apps.users.requests import UserRequest
from apps.users.selectors import user_list
from apps.users.services import user_delete_account
from apps.users.services import user_update
from core.api.schemas import ERRORS
from core.api.schemas import ErrorSchema
from core.api.schemas import InputSchema

router = Router(tags=["users"])


class UserOut(Schema):
    id: UUID = Field(validation_alias="public_id")
    name: str = Field(max_length=255)


class UserUpdateIn(InputSchema):
    # Optional, but not nullable: the default is never read, because the view passes
    # on only what the client sent (exclude_unset).
    name: str = Field(default_factory=str, max_length=255)


class AccountDeleteIn(InputSchema):
    # Stripped as allauth strips it at signup and login.
    password: Annotated[str, StringConstraints(strip_whitespace=True, max_length=128)]


@router.get("/", response={200: list[UserOut], **ERRORS})
@paginate
def users_list(request: UserRequest) -> QuerySet[User]:
    return user_list(user=request.user)


@router.get("/me/", response={200: UserOut, **ERRORS})
def users_me_get(request: UserRequest) -> User:
    return request.user


@router.patch("/me/", response={200: UserOut, **ERRORS})
def users_me_update(request: UserRequest, body: UserUpdateIn) -> User:
    return user_update(user=request.user, **body.model_dump(exclude_unset=True))


# A POST: a DELETE has no defined meaning for a body (RFC 9110, 9.3.5).
@router.post("/me/delete-account/", response={204: None, **ERRORS, 409: ErrorSchema})
def users_me_delete_account(
    request: UserRequest, body: AccountDeleteIn
) -> Status[None]:
    """Erase the caller's personal data and end their sessions. Irreversible."""
    user_delete_account(user=request.user, password=body.password)
    # The cookie sent next to an app's token may be another user's.
    if request.session.get(SESSION_KEY) == str(request.user.pk):
        logout(request)
    return Status(204, None)


@router.get("/{user_id}/", response={200: UserOut, **ERRORS})
def users_get(request: UserRequest, user_id: UUID) -> User:
    return get_object_or_404(user_list(user=request.user), public_id=user_id)


@router.patch("/{user_id}/", response={200: UserOut, **ERRORS})
def users_update(request: UserRequest, user_id: UUID, body: UserUpdateIn) -> User:
    user = get_object_or_404(user_list(user=request.user), public_id=user_id)
    return user_update(user=user, **body.model_dump(exclude_unset=True))
