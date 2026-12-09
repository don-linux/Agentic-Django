# Background tasks

Celery runs the work that does not fit in a request. It is wired and a worker runs by default, but the template ships no business task: `core.ping` is the only one, a no-op that tests and smoke checks use.

## How it is wired

- `config/celery.py` builds the app from the `CELERY_*` settings in `config/settings/base.py` and discovers the `tasks.py` of each installed app.
- The broker is database 1 of the same Valkey that holds the cache (`VALKEY_BROKER_DB`). Settings build its URL from `VALKEY_URL` and `VALKEY_PASSWORD`; `CELERY_BROKER_URL` replaces it when the broker runs somewhere else.
- There is no result backend. The outcome of a task lives in the model the task updates.
- Services enqueue with `core.tasks.enqueue_on_commit(task, **kwargs)`: the task is published after the commit, and never on a rollback.
- Tests run tasks inline, on an in-memory transport. They never reach a broker.

Tasks and their results are serialized as JSON only (`CELERY_TASK_SERIALIZER`, `CELERY_RESULT_SERIALIZER` and `CELERY_ACCEPT_CONTENT` in `config/settings/base.py`); a project that stores results keeps them JSON too. Django's own task framework (`django.tasks`) is wired to its `DummyBackend`: the default backend would run an accidental `enqueue()` inside the request, while the dummy runs nothing, so the mistake shows. Eager mode and the `memory://` broker exist only in `config/settings/test.py`.

## Writing a task

Add a task only when the work does not fit in a request: a report, an export, bulk email, an outgoing webhook, a call to a slow API. Anything that finishes in well under a second stays in the request.

- **Where.** `apps/<app>/tasks.py`, with `@shared_task` and an explicit `name="<app>.<task>"`. The name is what travels in the message, so moving or renaming the function later breaks nothing. Celery finds the file by itself.
- **Thin.** A task loads rows by id, calls a service and decides about retries. The logic lives in `services.py` and is tested there, without Celery.
- **Arguments.** Keyword arguments, with ids and plain JSON values. Never a model instance, a file or a secret: arguments are stored in Valkey and may reach a log. `enqueue_on_commit` refuses what Celery's JSON serializer cannot send (sets, model instances, other objects). That serializer also carries a UUID, a datetime, a date, a time and a Decimal, and gives them back as the same types.
- **Enqueue.** A service calls `core.tasks.enqueue_on_commit(task, **kwargs)`. The task is published after the commit, so the worker always finds the rows, and never on a rollback. If the broker is down at that moment (kombu's `OperationalError`), the error is logged and the request still succeeds, because its data is saved. Any other error is not swallowed: in tests, where tasks run inline, a task's own error fails the test. [Work that must not be lost](#recipe-work-that-must-not-be-lost) needs more than that.
- **Outcome.** Nothing stores what a task returns. The task writes its outcome to the row it works on (a status, a file, an error code), and the client reads that resource.
- **Twice is normal.** A task may run more than once: see [Idempotency](#idempotency).

`tasks.py` and `services.py` import each other: the service enqueues the task, and the task calls a service. Import the module, not the names (`from apps.reports import tasks`, then `tasks.report_generate`), and the cycle is harmless. Ruff forbids the other way out, an import inside the function (`PLC0415`).

In development the `celery_worker` service runs the tasks. It does not reload code, so restart it after changing a task: `docker compose -f docker/dev/compose.yaml restart celery_worker`.

Tests run tasks inline (`config/settings/test.py`). Test the service directly, call the task with `task.apply(kwargs=...)`, and test the enqueue by wrapping the call in `django_capture_on_commit_callbacks(execute=True)`: the task runs when the block ends. With `apply_async` patched, the same block shows one call after a commit and none after a rollback. The publish is a robust callback in tests too, so a task that raises is logged rather than raised; the `on_commit_errors` fixture fails the test unless it asserts on the error and clears the list ([development.md#test-fixtures](development.md#test-fixtures)).

Celery's `delay_on_commit` would raise if the broker is down after the commit; `core.tasks.enqueue_on_commit` logs instead, because a 500 would tell the client that data already saved was not.

## Recipe: a report built in the background

The client asks for a report, gets `202 Accepted` and polls it: model, service, task, endpoints and tests in [cookbook/background-report.md](cookbook/background-report.md).

## Idempotency

A message is acknowledged when its task ends, not when it starts (`CELERY_TASK_ACKS_LATE`). If the worker dies in the middle, or a deploy stops it, the message is delivered again. And a message that is not acknowledged within an hour (the visibility timeout) goes to another worker while the first one may still be running. So every task must give the same result when it runs twice:

- Lock the row first: `select_for_update()` inside `transaction.atomic()`.
- Return early when the work is already done.
- Keep the lock while doing the work, so a second delivery waits instead of working in parallel, and then returns early.
- When the work calls another system (a payment, a webhook), send it an idempotency key that is the same on every attempt: the row's `public_id`.
- Record progress in a status field, so a client and an operator can see where it stopped.

`report_build` above does all of this. What does not work: checking a flag without a lock, because two workers both read "not done"; or trusting that a message is delivered once.

## Retries

Retry only what may be gone on the next try: the database or another server not answering.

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

- Never `autoretry_for=(Exception,)`. A bug would run six times and still fail, and a task that is not idempotent would repeat its side effects each time.
- When the retries run out, record the failure in the row: `report_generate` above checks `self.request.retries`. Otherwise the client polls a report that says `running` forever.
- Never use a `countdown` or `eta` longer than an hour. Valkey delivers the message again every hour until it runs (the visibility timeout), so the task would run several times. For distant work, store the due time in a row and let a [periodic task](#periodic-tasks-beat) pick up what is due.
- A task that fails for good is an ERROR line in the worker's log, with its `task_id`, and an event in Sentry when it is on. Nothing else keeps it: there is no result backend.
- Publishing has its own short retry. `enqueue_on_commit` tries the broker three times within about a second (`CELERY_TASK_PUBLISH_RETRY_POLICY`) and then logs the error, so a broker that refuses connections does not hold a gunicorn thread.

## Recipe: work that must not be lost

Work that must survive a broker outage (a charge, a partner's webhook) goes through an outbox row written in the same transaction: [cookbook/outbox.md](cookbook/outbox.md).

## The worker in production

`docker/prod/compose.yaml` has a `celery_worker` service: the same image as `django`, started by `docker/prod/start-worker.sh`. It has no published port.

- **It starts after `django` is healthy**, because `django` applies the migrations. No task runs on an old schema.
- **It is on by default.** Without a worker, an enqueued task waits in the queue forever, without any error. A project that has no tasks yet may stop it:

  ```bash
  docker compose -f docker/prod/compose.yaml up -d --scale celery_worker=0
  ```

- **Health.** Its healthcheck asks the worker for a reply through the broker (`celery inspect ping`), so `docker compose ps` shows whether both are working. Docker reports an unhealthy container; it does not restart it.
- **Logs.** `docker compose -f docker/prod/compose.yaml logs -f celery_worker` prints one JSON object per line, like the web process. The exceptions are plain-text lines that are not logs: the system check's summary `start-worker.sh` prints, and Celery's notices when the worker stops (`worker: Hitting Ctrl+C again...`, `worker: Cold shutdown`). A line written while a task runs carries `task_id`, `task_name` and the `request_id` of the request that enqueued it.
- **Stopping.** On `docker stop` (and so on every deploy) the worker lets running tasks finish for 20 seconds (`CELERY_WORKER_SOFT_SHUTDOWN_TIMEOUT`), then returns the unfinished ones to the queue. They run again from the start after the restart, which is why every task must be idempotent.

Useful commands:

```bash
docker compose -f docker/prod/compose.yaml exec celery_worker celery --app config inspect registered
docker compose -f docker/prod/compose.yaml exec celery_worker celery --app config inspect active
```

Sizing, in `docker/prod/.env`:

| Variable | Default | What it sets |
| --- | --- | --- |
| `CELERY_WORKER_CONCURRENCY` | `2` | Worker processes. Each one holds a database connection |
| `CELERY_TASK_SOFT_TIME_LIMIT` | `1500` | Seconds before `SoftTimeLimitExceeded` is raised inside the task |
| `CELERY_TASK_TIME_LIMIT` | `1800` | Seconds before the task's process is killed |
| `CELERY_WORKER_MAX_TASKS_PER_CHILD` | `100` | Tasks a process runs before it is replaced |
| `CELERY_WORKER_MAX_MEMORY_PER_CHILD` | `200000` | Memory (KiB) a process may hold before it is replaced |
| `DOCKER_PROD_CELERY_WORKER_MEM_LIMIT` | `768m` | Memory limit of the container |
| `DOCKER_PROD_CELERY_WORKER_STOP_GRACE_PERIOD` | `60s` | Seconds Docker waits on stop before it kills the container |
| `CELERY_WORKER_LOG_LEVEL` | `INFO` | Log level of the worker |

The soft limit must stay below the hard limit, and both below 3600 seconds: Valkey delivers a message again when it is not acknowledged within an hour (the visibility timeout). Settings refuse to load otherwise.

Settings behind that behaviour (`config/settings/base.py`):

- The broker gives up on a connection after 2 seconds and on a socket operation after 5, longer than the cache's 1 second: a worker can wait, a web request cannot.
- `CELERY_TASK_ACKS_LATE` with `CELERY_TASK_RETRY_ON_WORKER_LOST` (not `task_reject_on_worker_lost`) redelivers a task whose worker died, and `CELERY_WORKER_PREFETCH_MULTIPLIER = 1` keeps each process from reserving tasks it cannot start. `core/tests/test_celery_worker.py` starts a real worker with these settings and checks each effect: a pickle message is refused, a busy worker leaves the other messages in the broker, a killed process's task runs again up to `max_retries`, no result is stored, and the worker's log lines are JSON.
- `CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP` and `CELERY_WORKER_CANCEL_LONG_RUNNING_TASKS_ON_CONNECTION_LOSS` become the defaults in Celery 6; they are set because, left unset, each logs a warning.
- Compose sets `REMAP_SIGTERM=SIGQUIT` on the worker; without it, the tasks a stopping worker had not finished would wait a whole visibility timeout (one hour) before another worker runs them.
- The worker healthcheck starts a Python process, so its interval stays long (60 seconds).
- `start-worker.sh` runs no migrations (the django service applies them) and passes `--quiet`, so the worker's output is log lines only.

## Periodic tasks (beat)

A periodic task is an entry in `CELERY_BEAT_SCHEDULE` (`config/settings/base.py`). The schedule is empty by default, and nothing sends it unless a beat process runs:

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

Beat is an optional compose profile:

```bash
docker compose -f docker/prod/compose.yaml --profile beat up -d
```

- **Run exactly one beat.** It has no lock: two beats send every periodic task twice. Never scale `celery_beat`.
- **Its state does not survive a restart.** The file with the last run of each entry lives in a tmpfs, so after a restart an entry waits for its next due time. A task that must not skip a period reads what is pending from the database instead of trusting the clock.
- **Beat only sends.** The `celery_worker` service runs the task, with the same rules as any other task.
- **Use it for distant work.** A `countdown` or `eta` longer than an hour is delivered again and again (the visibility timeout). Store the due time in a row and let a periodic task pick up what is due.

The host cron that deletes expired sessions (`clearsessions`, [NEXT-STEPS.md](NEXT-STEPS.md)) does not need beat.

Only beat's crontab schedules read `CELERY_TIMEZONE`. The beat service has no healthcheck on purpose.

## Database timeouts in tasks

Requests cancel a query after 30 seconds (`POSTGRES_STATEMENT_TIMEOUT_MS`). The worker gets 300 seconds instead (`CELERY_POSTGRES_STATEMENT_TIMEOUT_MS`), because a report may need one long query. It is never 0: a runaway query would keep its connection forever.

A task that needs more sets the timeout for its own transaction only:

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
