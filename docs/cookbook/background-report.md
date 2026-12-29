# A report built in the background

The client asks for a report, gets `202 Accepted` at once, and polls the report until it is done. This is a recipe: the template ships no `reports` app.

The model holds the state. `error_code` is a stable value for the client (`timeout`, `unavailable`, `failed`), never the text of an exception:

```python
# apps/reports/models.py
from __future__ import annotations

from typing import TYPE_CHECKING, override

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
from apps.reports.models import ReportRun, ReportStatus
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
from celery.exceptions import SoftTimeLimitExceeded, TimeLimitExceeded, WorkerLostError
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
from datetime import date, datetime
from uuid import UUID

from django.db.models import QuerySet
from django.shortcuts import get_object_or_404
from ninja import Router, Schema, Status
from ninja.pagination import paginate
from pydantic import Field

from apps.reports.models import ReportRun, ReportStatus
from apps.reports.selectors import report_run_list
from apps.reports.services import report_request
from apps.users.requests import UserRequest
from core.api.schemas import ERRORS, InputSchema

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

```python
# apps/reports/selectors.py
from __future__ import annotations

from typing import TYPE_CHECKING

from apps.reports.models import ReportRun

if TYPE_CHECKING:
    from django.db.models import QuerySet

    from apps.users.models import User


def report_run_list(*, user: User) -> QuerySet[ReportRun]:
    return ReportRun.objects.filter(requested_by=user).order_by("-created_at", "-id")
```

```diff
# config/api.py
+from apps.reports.api.views import router as reports_router
 from apps.users.api.views import router as users_router
@@
 api.add_router("/users/", users_router)
+api.add_router("/reports/", reports_router)
```

`Status(202, ...)` picks the response schema ([Ninja: multiple response schemas](https://django-ninja.dev/guide/responses/#multiple-response-schemas)).

What the client sees:

```text
POST /api/v1/reports/  {"month": "2026-10-01"}
  202 Accepted
  {"id": "<id>", "month": "2026-10-01", "status": "pending", "error_code": "", ...}

GET /api/v1/reports/<id>/
  200, "status": "running"   ...and later "done", or "failed" with an error_code
```

- The file is the owner's. Once the status is `done`, a download operation serves it ([private-files.md](private-files.md)).
- Each request starts minutes of work, so give the endpoint a throttle of its own ([api.md](../api.md#throttling)).

Tests, besides the usual ones of an endpoint (AGENTS.md, "Testing"):

```python
# apps/reports/tests/test_reports.py
from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING
from unittest import mock

import pytest
from celery.exceptions import Retry, SoftTimeLimitExceeded, WorkerLostError

from apps.reports import services, tasks
from apps.reports.models import ReportRun

if TYPE_CHECKING:
    from django.test import Client
    from pytest_django.fixtures import DjangoCaptureOnCommitCallbacks

    from apps.users.models import User

pytestmark = pytest.mark.django_db


@pytest.fixture
def report(user: User) -> ReportRun:
    return ReportRun.objects.create(requested_by=user, month=dt.date(2026, 10, 1))


def _state(report: ReportRun) -> tuple[str, str]:
    report.refresh_from_db()
    return report.status, report.error_code


def test_a_request_is_accepted_and_enqueued_after_the_commit(
    user_client: Client,
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
) -> None:
    with (
        mock.patch.object(tasks.report_generate, "apply_async") as publish,
        django_capture_on_commit_callbacks(execute=True),
    ):
        response = user_client.post(
            "/api/v1/reports/", {"month": "2026-10-15"}, content_type="application/json"
        )
        publish.assert_not_called()

    assert response.status_code == 202
    assert (response.json()["month"], response.json()["status"]) == (
        "2026-10-01",
        "pending",
    )
    publish.assert_called_once_with(kwargs={"report_id": ReportRun.objects.get().pk})


def test_a_second_run_keeps_the_first_file(report: ReportRun) -> None:
    names = []
    for _ in range(2):
        tasks.report_generate.apply(kwargs={"report_id": report.pk})
        assert _state(report) == ("done", "")
        names.append(report.file.name)

    assert names[0] == names[1]


@pytest.mark.parametrize(
    ("error", "code"),
    [
        (SoftTimeLimitExceeded(), "timeout"),
        (ConnectionError(), "unavailable"),
        (RuntimeError(), "failed"),
    ],
    ids=["timeout", "last-retry", "bug"],
)
def test_a_report_that_cannot_be_built_is_failed(
    report: ReportRun, error: Exception, code: str
) -> None:
    with mock.patch.object(services, "report_build", side_effect=error):
        tasks.report_generate.apply(
            kwargs={"report_id": report.pk}, retries=5, throw=False
        )
    assert _state(report) == ("failed", code)

    # It can be built again.
    tasks.report_generate.apply(kwargs={"report_id": report.pk})
    assert _state(report) == ("done", "")


def test_a_transient_error_is_retried(report: ReportRun) -> None:
    with (
        mock.patch.object(services, "report_build", side_effect=ConnectionError),
        pytest.raises(Retry),
    ):
        tasks.report_generate.apply(kwargs={"report_id": report.pk})

    assert _state(report) == ("pending", "")


def test_a_killed_process_leaves_the_report_failed(report: ReportRun) -> None:
    kwargs = {"report_id": report.pk}
    with mock.patch.object(tasks.report_lost, "delay") as delay:
        tasks.report_generate_killed(kwargs=kwargs, exception=WorkerLostError())
        tasks.report_generate_killed(kwargs=kwargs, exception=RuntimeError())

    delay.assert_called_once_with(**kwargs)
    tasks.report_lost.apply(kwargs=kwargs)
    assert _state(report) == ("failed", "failed")
```

```diff
# core/tests/test_openapi_conformance.py
 from typing import TYPE_CHECKING
+from datetime import date
@@
+from apps.reports.models import ReportRun
 from apps.users.models import User
@@
     "user_id": lambda caller: str(caller.public_id),
+    "report_id": lambda caller: str(
+        ReportRun.objects.create(requested_by=caller, month=date.min).public_id
+    ),
```
