# A report built in the background

The client asks for a report, gets `202 Accepted` at once, and polls the report until it is done. This is a recipe: the template ships no `reports` app.

The model holds the state. `error_code` is a stable value for the client (`timeout`, `unavailable`, `failed`), never the text of an exception:

```python
# apps/reports/models.py
from __future__ import annotations

from typing import TYPE_CHECKING
from typing import override

from django.conf import settings
from django.core.validators import FileExtensionValidator
from django.db import models

from core.models import BaseModel  # docs/cookbook/base-model.md

if TYPE_CHECKING:
    import datetime as dt

    from django.db.models.expressions import Combinable

    from apps.users.models import User


class ReportRun(BaseModel):
    """One request for a report, and where its file ends up."""

    class Status(models.TextChoices):
        PENDING = "pending"
        RUNNING = "running"
        DONE = "done"
        FAILED = "failed"

    requested_by: models.ForeignKey[User | Combinable, User] = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="report_runs",
    )
    month: models.DateField[str | dt.date | Combinable, dt.date] = models.DateField()
    status: models.CharField[str | int | Combinable, str] = models.CharField(
        max_length=10, choices=Status, default=Status.PENDING
    )
    # A stable code for the client, never the text of an exception.
    error_code: models.CharField[str | int | Combinable, str] = models.CharField(
        max_length=50, blank=True
    )
    # The owner's data: "default" is public, so give it a storage nothing serves
    # publicly before it ships (files.md#names).
    file: models.FileField = models.FileField(
        upload_to="reports/",
        validators=[FileExtensionValidator(["csv"])],
        blank=True,
    )

    class Meta(BaseModel.Meta):
        indexes = [
            # The owner's list, newest first (reports_list).
            models.Index(
                fields=["requested_by", "-created_at"], name="reports_owner_idx"
            ),
        ]

    @override
    def __str__(self) -> str:
        return f"{self.month:%Y-%m} ({self.status})"
```

The services do the work. `report_build` can run twice:

```python
# apps/reports/services.py
from __future__ import annotations

import csv
import io
from typing import TYPE_CHECKING

from django.core.files.base import ContentFile
from django.db import transaction

# The module, not the task: tasks.py imports this file too.
from apps.reports import tasks
from apps.reports.models import ReportRun
from core.tasks import enqueue_on_commit

if TYPE_CHECKING:
    import datetime as dt

    from apps.users.models import User


@transaction.atomic
def report_request(*, user: User, month: dt.date) -> ReportRun:
    report = ReportRun(requested_by=user, month=month)
    report.full_clean()
    report.save()
    # Published after the commit, so the worker always finds the row. The
    # argument is the id: the task loads the rest.
    enqueue_on_commit(tasks.report_generate, report_id=report.pk)
    return report


def report_build(*, report_id: int) -> None:
    """Build the file of a report. A second run finds it done and does nothing."""
    with transaction.atomic():
        report = ReportRun.objects.select_for_update().get(pk=report_id)
        if report.status == ReportRun.Status.DONE:
            return
        # Committed at once, so the client sees "running" while the file is built.
        report.status = ReportRun.Status.RUNNING
        report.error_code = ""
        report.full_clean()
        report.save(update_fields=["status", "error_code"])
    with transaction.atomic():
        # The row stays locked while the file is built: a second delivery of the
        # same task waits here, and then finds the report done.
        report = ReportRun.objects.select_for_update().get(pk=report_id)
        if report.status == ReportRun.Status.DONE:
            return
        # A generated name, never one a client chose (files.md#names).
        report.file.save(
            f"{report.public_id}.csv", ContentFile(_render(report)), save=False
        )
        report.status = ReportRun.Status.DONE
        report.full_clean()
        report.save(update_fields=["file", "status"])


@transaction.atomic
def report_fail(*, report_id: int, error_code: str) -> None:
    """Record that a report could not be built, unless another run finished it."""
    report = ReportRun.objects.select_for_update().get(pk=report_id)
    if report.status == ReportRun.Status.DONE:
        return
    report.status = ReportRun.Status.FAILED
    report.error_code = error_code
    report.full_clean()
    report.save(update_fields=["status", "error_code"])


def _render(report: ReportRun) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["month", "requested_by"])
    # The real query goes here. Read large tables with iterator(chunk_size=2000).
    writer.writerow([f"{report.month:%Y-%m}", report.requested_by.public_id])
    return buffer.getvalue().encode()
```

The task is thin. It retries what may pass, and records what will not:

```python
# apps/reports/tasks.py
from __future__ import annotations

from typing import TYPE_CHECKING
from typing import Any

from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded
from django.db import OperationalError

# The module, not the functions: services.py imports this file too.
from apps.reports import services

if TYPE_CHECKING:
    from celery import Task

# Errors that may be gone on the next try. Never (Exception,).
TRANSIENT_ERRORS = (OperationalError, ConnectionError, TimeoutError)


@shared_task(
    bind=True,
    name="reports.generate",
    autoretry_for=TRANSIENT_ERRORS,
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
)
def report_generate(self: Task[Any, Any], *, report_id: int) -> None:
    try:
        services.report_build(report_id=report_id)
    except SoftTimeLimitExceeded:
        # CELERY_TASK_SOFT_TIME_LIMIT has passed; the hard limit kills the
        # process soon. Say so while there is time.
        services.report_fail(report_id=report_id, error_code="timeout")
    except TRANSIENT_ERRORS:
        if self.request.retries >= (self.max_retries or 0):
            services.report_fail(report_id=report_id, error_code="unavailable")
        raise
    except Exception:
        # A bug: no retry would fix it. The client must not poll forever.
        services.report_fail(report_id=report_id, error_code="failed")
        raise
```

The view answers `202` with the address to poll:

```python
# apps/reports/api/views.py
from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING
from typing import Any
from uuid import UUID

from django.http import HttpRequest
from django.http import HttpResponse
from django.urls import reverse
from ninja import Router
from ninja import Status
from ninja.pagination import paginate
from pydantic import Field

from apps.reports.selectors import report_run_list
from apps.reports.selectors import report_run_visible
from apps.reports.services import report_request
from apps.users.models import User
from core.api.auth import request_user
from core.api.pagination import PageNumberPagination
from core.api.responses import LIST_ERRORS
from core.api.responses import LOOKUP_ERRORS
from core.api.responses import WRITE_ERRORS
from core.api.responses import response_docs
from core.api.schemas import BaseSchema
from core.api.schemas import InputSchema
from core.api.schemas import PublicIdPath
# UTCDateTime: add it first, from docs/cookbook/request-types.md.

if TYPE_CHECKING:
    from django.db.models import QuerySet

    from apps.reports.models import ReportRun

router = Router(tags=["reports"])

# A month, "2026-10", in years 1000 to 9999: its first day is always a date.
MONTH = r"^[1-9][0-9]{3}-(?:0[1-9]|1[0-2])$"


class ReportRunIn(InputSchema):
    month: str = Field(pattern=MONTH)


class ReportRunOut(BaseSchema):
    id: UUID = Field(json_schema_extra={"readOnly": True})
    url: str = Field(json_schema_extra={"format": "uri", "readOnly": True})
    month: str
    status: str = Field(json_schema_extra={"readOnly": True})
    error_code: str = Field(json_schema_extra={"readOnly": True})
    created_at: UTCDateTime = Field(json_schema_extra={"readOnly": True})

    @staticmethod
    def resolve_id(obj: ReportRun) -> UUID:
        return obj.public_id

    @staticmethod
    def resolve_month(obj: ReportRun) -> str:
        return f"{obj.month:%Y-%m}"

    @staticmethod
    def resolve_url(obj: ReportRun, context: dict[str, Any] | None = None) -> str:
        return _report_url((context or {}).get("request"), obj)


def _report_url(request: HttpRequest | None, report: ReportRun) -> str:
    # build_absolute_uri() adds the host.
    path = reverse("api:reports_get", kwargs={"id": report.public_id})
    return request.build_absolute_uri(path) if request is not None else path


@router.get(
    "/",
    response={200: list[ReportRunOut], **LIST_ERRORS},
    openapi_extra=response_docs(LIST_ERRORS),
    operation_id="reports_list",
)
@paginate(PageNumberPagination)
def reports_list(request: HttpRequest) -> QuerySet[ReportRun]:
    return report_run_list(user=request_user(request, User))


@router.post(
    "/",
    response={202: ReportRunOut, **WRITE_ERRORS},
    openapi_extra=response_docs(WRITE_ERRORS),
    operation_id="reports_create",
)
def reports_create(
    request: HttpRequest, response: HttpResponse, body: ReportRunIn
) -> Status[ReportRun]:
    month = dt.date.fromisoformat(f"{body.month}-01")
    report = report_request(user=request_user(request, User), month=month)
    # 202: accepted, not done. The client polls Location until the status is
    # "done" or "failed".
    response["Location"] = _report_url(request, report)
    return Status(202, report)


@router.get(
    "/{public_id:id}/",
    response={200: ReportRunOut, **LOOKUP_ERRORS},
    openapi_extra=response_docs(LOOKUP_ERRORS),
    operation_id="reports_get",
)
def reports_get(request: HttpRequest, report_id: PublicIdPath) -> ReportRun:
    return report_run_visible(user=request_user(request, User), public_id=report_id)
```

The selectors `report_run_list` and `report_run_visible` scope reports to their owner, as `user_list` and `user_visible` do in `apps/users/selectors.py`. `Status(202, ...)` picks the response schema ([Ninja: multiple response schemas](https://django-ninja.dev/guide/responses/#multiple-response-schemas)) and the temporal `response` argument carries the header ([Ninja: setting headers](https://django-ninja.dev/guide/temporal-response/#setting-headers)).

What the client sees:

```text
POST /api/v1/reports/  {"month": "2026-10"}
  202 Accepted, Location: <absolute URL of /api/v1/reports/<id>/>
  {"id": "<id>", "month": "2026-10", "status": "pending", "error_code": "", ...}

GET /api/v1/reports/<id>/
  200, "status": "running"   ...and later "done", or "failed" with an error_code
```

The rest is the same as for any resource:

- Add the app to `LOCAL_APPS`, mount the router in `config/api.py` (served under `/api/v1/`), run `python manage.py makemigrations reports --name create_report_run`, and regenerate `docs/openapi.json`.
- The file is the owner's. Serve it once the status is `done`, from a download operation scoped to the owner and a storage nothing serves publicly ([files.md](../files.md#names)).
- Each request starts minutes of work, so give the endpoint a scoped throttle ([api.md](../api.md#throttling)).
- Tests, besides the usual ones of an endpoint (AGENTS.md, "Testing"): the task is enqueued once after the commit and never after a rollback; building twice keeps the first file; the soft time limit, a bug and the last retry each leave the report `failed`; a failed report can be built again.
