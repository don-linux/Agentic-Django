# A report built in the background

The client asks for a report, gets `202 Accepted` at once, and polls the report until it is done. This is a recipe: the template ships no `reports` app.

The model holds the state. `error_code` is a stable value for the client (`timeout`, `unavailable`, `failed`), never the text of an exception:

```python
# apps/reports/models.py
from __future__ import annotations

from typing import TYPE_CHECKING
from typing import override

from django.conf import settings
from django.core.files.storage import storages
from django.db import models

from core.models import BaseModel

if TYPE_CHECKING:
    from django.core.files.storage import Storage


def private_storage() -> Storage:
    return storages["private"]


class ReportStatus(models.TextChoices):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class ReportRun(BaseModel):
    """One request for a report, and where its file ends up."""

    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="report_runs",
    )
    month = models.DateField()
    status = models.CharField(
        max_length=10, choices=ReportStatus, default=ReportStatus.PENDING
    )
    # A stable code for the client, never the text of an exception.
    error_code = models.CharField(max_length=50, blank=True)
    file = models.FileField(storage=private_storage, upload_to="reports/", blank=True)

    class Meta:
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
from apps.reports.models import ReportStatus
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
        if report.status == ReportStatus.DONE:
            return
        # Committed at once, so the client sees "running" while the file is built.
        report.status = ReportStatus.RUNNING
        report.error_code = ""
        report.full_clean()
        report.save(update_fields=["status", "error_code"])
    with transaction.atomic():
        # The row stays locked while the file is built: a second delivery of the
        # same task waits here, and then finds the report done.
        report = ReportRun.objects.select_for_update().get(pk=report_id)
        if report.status == ReportStatus.DONE:
            return
        report.file.save(
            f"{report.public_id}.csv", ContentFile(_render(report)), save=False
        )
        report.status = ReportStatus.DONE
        report.full_clean()
        report.save(update_fields=["file", "status"])


@transaction.atomic
def report_fail(*, report_id: int, error_code: str) -> None:
    """Record that a report could not be built, unless another run finished it."""
    report = ReportRun.objects.select_for_update().get(pk=report_id)
    if report.status == ReportStatus.DONE:
        return
    report.status = ReportStatus.FAILED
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

from celery import shared_task
from celery.exceptions import SoftTimeLimitExceeded
from celery.exceptions import TimeLimitExceeded
from celery.exceptions import WorkerLostError
from celery.signals import task_failure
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
def report_generate(self: Task[[int], None], *, report_id: int) -> None:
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


@shared_task(
    name="reports.lost",
    autoretry_for=TRANSIENT_ERRORS,
    retry_backoff=True,
    max_retries=5,
)
def report_lost(*, report_id: int) -> None:
    services.report_fail(report_id=report_id, error_code="failed")


@task_failure.connect(sender=report_generate)
def report_generate_killed(
    *, kwargs: dict[str, int], exception: BaseException, **_: object
) -> None:
    """
    Record a process that was killed: out of memory, or over the hard time limit.

    None of the code of report_generate ran then. Celery calls this in the worker's
    main process, when no retry is left. That process must not wait for the row, which
    the one it is about to kill may hold: it only sends a task.
    """
    if isinstance(exception, (TimeLimitExceeded, WorkerLostError)):
        report_lost.delay(**kwargs)
```

The view answers `202` with the report to poll:

```python
# apps/reports/api/views.py
from datetime import date
from datetime import datetime
from uuid import UUID

from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from ninja import Router
from ninja import Schema
from ninja import Status
from ninja.pagination import paginate
from pydantic import Field

from apps.reports.models import ReportRun
from apps.reports.models import ReportStatus
from apps.reports.selectors import report_run_list
from apps.reports.services import report_request
from apps.users.requests import UserRequest
from core.api.schemas import ERRORS
from core.api.schemas import InputSchema

router = Router(tags=["reports"])


class ReportRunIn(InputSchema):
    month: date


class ReportRunOut(Schema):
    id: UUID = Field(validation_alias="public_id")
    month: date
    status: ReportStatus
    error_code: str
    created_at: datetime


@router.get("/", response={200: list[ReportRunOut], **ERRORS})
@paginate
def reports_list(request: UserRequest) -> QuerySet[ReportRun]:
    return report_run_list(user=request.user)


@router.post("/", response={202: ReportRunOut, **ERRORS})
def reports_create(request: UserRequest, body: ReportRunIn) -> Status[ReportRun]:
    # 202: accepted, not done. The client polls the report until its status is
    # "done" or "failed".
    month = body.month.replace(day=1)
    return Status(202, report_request(user=request.user, month=month))


@router.get("/{report_id}/", response={200: ReportRunOut, **ERRORS})
def reports_get(request: UserRequest, report_id: UUID) -> ReportRun:
    return get_object_or_404(report_run_list(user=request.user), public_id=report_id)
```

The selector `report_run_list` scopes reports to their owner, as `user_list` does in `apps/users/selectors.py`. `Status(202, ...)` picks the response schema ([Ninja: multiple response schemas](https://django-ninja.dev/guide/responses/#multiple-response-schemas)).

What the client sees:

```text
POST /api/v1/reports/  {"month": "2026-10-01"}
  202 Accepted
  {"id": "<id>", "month": "2026-10-01", "status": "pending", "error_code": "", ...}

GET /api/v1/reports/<id>/
  200, "status": "running"   ...and later "done", or "failed" with an error_code
```

The rest is the same as for any resource:

- Add the app to `LOCAL_APPS`, mount the router in `config/api.py` (served under `/api/v1/`), run `python manage.py makemigrations reports --name create_report_run`, and regenerate `docs/openapi.json`.
- The file is the owner's. Once the status is `done`, a download operation serves it ([private-files.md](private-files.md)).
- Each request starts minutes of work, so give the endpoint a throttle of its own ([api.md](../api.md#throttling)).
- Tests, besides the usual ones of an endpoint (AGENTS.md, "Testing"): the task is enqueued once after the commit and never after a rollback; building twice keeps the first file; the soft time limit, a bug, the last retry (`apply(kwargs=..., retries=5)`) and a lost process (call `report_generate_killed` with a `WorkerLostError`, then `report_lost.apply(...)`) each leave the report `failed`; a failed report can be built again.
