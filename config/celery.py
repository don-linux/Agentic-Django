"""
The Celery app: every CELERY_* setting without the prefix, and the tasks.py of
each installed app. See docs/tasks.md#how-it-is-wired.
"""

import os

from celery import Celery
from celery import Task
from celery.signals import before_task_publish
from celery.signals import task_postrun
from celery.signals import task_prerun

from core.logging import REQUEST_ID_HEADER
from core.logging import bind_task
from core.logging import unbind_task
from core.middleware import request_id_var

# Set before the app is built: Celery installs its Django integration only when
# this variable exists. See docs/settings.md#settings-module-default.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.production")

app = Celery("config")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()


@before_task_publish.connect
def add_request_id(headers: dict[str, object], **_kwargs: object) -> None:
    """Send the request id with every message, so the task logs under it."""
    headers.setdefault(REQUEST_ID_HEADER, request_id_var.get())


@task_prerun.connect
def bind_log_context[**P](
    task_id: str, task: Task[P, object], **_kwargs: object
) -> None:
    """Give every log line and Sentry event of a task its ids and its name."""
    headers = task.request.headers or {}
    bind_task(
        task_id=task_id,
        task_name=task.name,
        request_id=headers.get(REQUEST_ID_HEADER),
    )


@task_postrun.connect
def clear_log_context(task_id: str, **_kwargs: object) -> None:
    unbind_task(task_id=task_id)
