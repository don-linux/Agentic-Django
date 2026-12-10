# Background tasks

Celery is wired with a worker running by default; no business task ships (`core.ping` is a no-op for tests and smoke checks). Design: [ARCHITECTURE.md#background-tasks](ARCHITECTURE.md#background-tasks).

## How it is wired

- `config/celery.py` reads the `CELERY_*` settings of `config/settings/base.py` and autodiscovers each app's `tasks.py`.
- Broker: Valkey DB 1 (`VALKEY_BROKER_DB`), URL built from `VALKEY_URL` + `VALKEY_PASSWORD`; `CELERY_BROKER_URL` overrides it.
- No result backend; JSON serialization only (a project that stores results keeps them JSON).
- `django.tasks` points at its `DummyBackend` so an accidental `enqueue()` visibly does nothing; Ruff bans it.
- Eager mode and `memory://` exist only in `config/settings/test.py`.

## Writing a task

Only for work that does not fit a request (reports, exports, bulk email, webhooks, slow APIs).

- `apps/<app>/tasks.py`, `@shared_task(name="<app>.<task>")`: the name travels in the message, so renames are safe.
- Thin: load by id, call a service, decide retries. Logic and its tests live in the service.
- Keyword arguments with ids and JSON values (UUID, datetime, date, time, Decimal round-trip). Never models, files or secrets: arguments sit in Valkey and may be logged. `enqueue_on_commit` refuses what JSON cannot carry.
- Enqueue with `core.tasks.enqueue_on_commit(task, **kwargs)`: published after commit, never on rollback. A broker `OperationalError` is logged (after ~1 s of retries, `CELERY_TASK_PUBLISH_RETRY_POLICY`) and the request succeeds, since its data is saved; Celery's `delay_on_commit` would 500 instead. Other errors propagate.
- The outcome goes into the row the task works on; clients poll it.
- Tasks run more than once: [Idempotency](#idempotency).
- `tasks.py` and `services.py` import each other: import the module (`from apps.reports import tasks`), not names; function-level imports are banned (`PLC0415`).
- Dev worker does not reload: `docker compose -f docker/dev/compose.yaml restart celery_worker`.
- Tests: test the service directly; `task.apply(kwargs=...)`; wrap the enqueue in `django_capture_on_commit_callbacks(execute=True)` with `apply_async` patched (one call after commit, none after rollback). A raising robust callback is caught by `on_commit_errors` ([development.md#test-fixtures](development.md#test-fixtures)).

## Recipe: a report built in the background

202 + polling, with model, service, task, endpoints and tests: [cookbook/background-report.md](cookbook/background-report.md).

## Idempotency

`CELERY_TASK_ACKS_LATE`: a worker death or deploy redelivers the message, and a message unacknowledged for an hour (visibility timeout) goes to another worker while the first may still run. So:

- Lock the row (`select_for_update()` in `transaction.atomic()`), return early if done, keep the lock while working.
- Send external systems an idempotency key stable across attempts (the row's `public_id`).
- Record progress in a status field.
- A flag checked without a lock is not idempotent.

## Retries

Retry only transient errors:

```python
TRANSIENT_ERRORS = (OperationalError, ConnectionError, TimeoutError)


@shared_task(
    name="reports.generate",
    autoretry_for=TRANSIENT_ERRORS,
    retry_backoff=True,  # about 1 s, 2 s, 4 s... between tries
    retry_backoff_max=600,  # never more than 10 minutes
    retry_jitter=True,  # a random part, so tasks do not all retry at once
    max_retries=5,
)
```

- Never `autoretry_for=(Exception,)`.
- When retries run out, record the failure in the row (check `self.request.retries`), or the client polls `running` forever.
- Never a `countdown`/`eta` over an hour (redelivered hourly); store the due time and use a [periodic task](#periodic-tasks-beat).
- A final failure is only an ERROR log line with `task_id` (and a Sentry event).

## Recipe: work that must not be lost

An outbox row in the same transaction: [cookbook/outbox.md](cookbook/outbox.md).

## The worker in production

`celery_worker` in `docker/prod/compose.yaml`: same image, `docker/prod/start-worker.sh`, no port.

- Starts after `django` is healthy (migrations applied).
- On by default (no worker means tasks wait silently); without tasks: `docker compose -f docker/prod/compose.yaml up -d --scale celery_worker=0`.
- Healthcheck: `celery inspect ping` through the broker, every 60 s. Docker reports, does not restart.
- Logs: JSON lines with `task_id`, `task_name`, `request_id` (check summary and shutdown notices stay plain text).
- On stop, running tasks get 20 s (`CELERY_WORKER_SOFT_SHUTDOWN_TIMEOUT`), then return to the queue and rerun from the start. `REMAP_SIGTERM=SIGQUIT` in Compose makes that immediate instead of after the visibility timeout.
- Inspect: `docker compose -f docker/prod/compose.yaml exec celery_worker celery --app config inspect registered` (or `active`).

| Variable | Default | What it sets |
| --- | --- | --- |
| `CELERY_WORKER_CONCURRENCY` | `2` | Processes (one DB connection each) |
| `CELERY_TASK_SOFT_TIME_LIMIT` | `1500` | Seconds before `SoftTimeLimitExceeded` |
| `CELERY_TASK_TIME_LIMIT` | `1800` | Seconds before the process is killed |
| `CELERY_WORKER_MAX_TASKS_PER_CHILD` | `100` | Tasks before a process is replaced |
| `CELERY_WORKER_MAX_MEMORY_PER_CHILD` | `200000` | KiB before a process is replaced |
| `DOCKER_PROD_CELERY_WORKER_MEM_LIMIT` | `768m` | Container memory limit |
| `DOCKER_PROD_CELERY_WORKER_STOP_GRACE_PERIOD` | `60s` | Docker stop grace |
| `CELERY_WORKER_LOG_LEVEL` | `INFO` | Log level |

- Soft < hard < 3600 s (visibility timeout); settings refuse otherwise.
- Broker timeouts 2 s connect / 5 s socket (a worker can wait longer than a request).
- `CELERY_TASK_ACKS_LATE` + `CELERY_TASK_RETRY_ON_WORKER_LOST`, `CELERY_WORKER_PREFETCH_MULTIPLIER = 1`. `core/tests/test_celery_worker.py` proves the effects with a real worker (pickle refused, no prefetch hoarding, killed task rerun, no result stored, JSON logs).

## Periodic tasks (beat)

Entries in `CELERY_BEAT_SCHEDULE` (`config/settings/base.py`, empty by default), sent only while a beat runs:

```python
from celery.schedules import crontab

CELERY_BEAT_SCHEDULE = {
    "reports-monthly-totals": {
        "task": "reports.monthly_totals",
        # 05:00 on the first day of each month, in TIME_ZONE.
        "schedule": crontab(minute="0", hour="5", day_of_month="1"),
    },
}
```

Start with `docker compose -f docker/prod/compose.yaml --profile beat up -d`.

- Exactly one beat (no lock; two send everything twice).
- Its state lives in a tmpfs: after a restart an entry waits for its next due time. A task that must not skip a period reads pending work from the database.
- Only crontab schedules read `CELERY_TIMEZONE`. No healthcheck, on purpose.
- The host cron for expired sessions ([NEXT-STEPS.md](NEXT-STEPS.md)) does not need beat.

## Database timeouts in tasks

The worker's statement timeout is 300 s (`CELERY_POSTGRES_STATEMENT_TIMEOUT_MS`), never 0. A task needing more sets it for its own transaction:

```python
from django.db import connection
from django.db import transaction


def monthly_totals_build(*, month: str) -> None:
    with transaction.atomic():
        with connection.cursor() as cursor:
            # Lasts until this transaction ends. Never 0.
            cursor.execute("SET LOCAL statement_timeout = '15min'")
        ...
```
