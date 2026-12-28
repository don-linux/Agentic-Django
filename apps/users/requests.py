"""The request type of an operation that needs a signed-in user."""

from typing import TYPE_CHECKING

from django.http import HttpRequest

if TYPE_CHECKING:
    from apps.users.models import User


class UserRequest(HttpRequest):
    """A request API_AUTH let through, so request.user is a User, never anonymous.

    The pattern django-stubs documents. For an operation with auth=None, use
    HttpRequest.
    """

    user: User
