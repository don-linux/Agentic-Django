"""The project API, served at /api/v1/ (config/urls.py)."""

from typing import TYPE_CHECKING
from typing import override

from django.conf import settings
from django.contrib.admin.views.decorators import staff_member_required
from ninja import NinjaAPI

from apps.users.api.views import router as users_router
from core.api.auth import API_AUTH
from core.api.exceptions import register_exception_handlers
from core.api.throttling import AnonThrottle
from core.api.throttling import UserThrottle

if TYPE_CHECKING:
    from ninja.operation import Operation


class ProjectAPI(NinjaAPI):
    """NinjaAPI whose operationId is the view's name, so generated clients read well.

    https://django-ninja.dev/guide/operations/#operation_id
    """

    @override
    def get_openapi_operation_id(self, operation: Operation) -> str:
        return operation.view_func.__name__


api = ProjectAPI(
    title="Project API",
    version="1.0.0",
    description=(
        "The Project JSON API. Account endpoints under /_allauth/ belong to "
        "django-allauth and keep its own format (docs/api.md)."
    ),
    urls_namespace="api",
    auth=API_AUTH,
    throttle=[AnonThrottle(), UserThrottle()],
    openapi_url=settings.API_SCHEMA_URL,
    docs_url="/docs/",
    docs_decorator=staff_member_required,
)
register_exception_handlers(api)

api.add_router("/users/", users_router)
