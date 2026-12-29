# Background tasks

Celery with a Valkey broker ([Celery: Django](https://docs.celeryq.dev/en/stable/django/first-steps-with-django.html)). No business task ships; `core.ping` is for smoke checks.

## How it is wired

- `config/celery.py` reads the `CELERY_*` settings and autodiscovers each app's `tasks.py`.
- Broker: `VALKEY_URL` on database 1 (`CELERY_BROKER_URL` overrides). No result backend; JSON only.
- `CELERY_TASK_ACKS_LATE`, `RETRY_ON_WORKER_LOST`, prefetch 1: a task can run more than once.
- Every message carries the request id, so a task logs under the id of the request that enqueued it.

## Writing a task

1. Put it in `apps/<app>/tasks.py` with `@shared_task(name="<app>.<task>")`.
2. Keep it thin: load by id, call a service, decide retries. Test the service.
3. Pass keyword arguments with ids and JSON values; never models, files or secrets.
4. Enqueue with `core.tasks.enqueue_on_commit(task, **kwargs)`: published after commit, never on rollback.
5. Write the outcome to the row; clients poll it.
6. Return nothing, or ids: Celery logs the return value and the exception message.
7. Make it [idempotent](#idempotency) and retry only [transient errors](#retries).

Recipe: [cookbook/background-report.md](cookbook/background-report.md). Work that must not be lost: [cookbook/outbox.md](cookbook/outbox.md).

## Idempotency

- Lock the row (`select_for_update()` in `transaction.atomic()`) and return early if done.
- Send external systems a stable idempotency key (the row's `public_id`).

## Retries

```python
@shared_task(
    name="reports.generate",
    autoretry_for=(OperationalError, ConnectionError, TimeoutError),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
)
```

- Never `autoretry_for=(Exception,)`: it hides a bug until the last retry. One exception: [deleting a file](cookbook/private-files.md), where every storage has errors of its own and trying again does no harm.
- When retries run out, record the failure in the row.
- Never a `countdown` over twice `CELERY_TASK_TIME_LIMIT` (an hour by default): the broker delivers the task again. Use a [periodic task](#periodic-tasks-beat).

## Testing

In tests the broker is in memory and nothing consumes it: a request that enqueues a task does not run it, so no test, the generated requests of the contract test included, reaches what a task calls. [Celery advises against eager mode](https://docs.celeryq.dev/en/stable/userguide/testing.html), which only imitates a worker.

- The service enqueues: patch the task's `apply_async` and capture the commit, as `core/tests/test_tasks.py` does.
- The task works: `report_generate.apply(kwargs={"report_id": report.pk})` runs it in the test and raises its error. With `autoretry_for`, an error that would be retried raises `celery.exceptions.Retry` instead: add `retries=5`, its `max_retries`, to test what happens after the last one.

## The worker in production

- `celery_worker` in `docker/prod/compose.yaml`, same image, on by default. Without tasks: `DOCKER_PROD_CELERY_WORKER_REPLICAS=0` in `docker/prod/.env`, and `DOCKER_DEV_CELERY_WORKER_REPLICAS=0` in `docker/dev/.env` for development.
- Running tasks get 20 s on stop, then go back to the queue. The tasks of a worker that was killed instead come back an hour later (twice `CELERY_TASK_TIME_LIMIT`).
- Inspect: `docker compose -f docker/prod/compose.yaml exec celery_worker celery --app config inspect active`.
- Tune `CELERY_WORKER_CONCURRENCY`, `CELERY_TASK_SOFT_TIME_LIMIT` < `CELERY_TASK_TIME_LIMIT` ([docker/prod/.env.example](../docker/prod/.env.example)).
- The worker's statement timeout is 300 s; a longer task sets `SET LOCAL statement_timeout` in its own transaction.

## Periodic tasks (beat)

Add entries to `CELERY_BEAT_SCHEDULE` in `config/settings/base.py` ([Celery: periodic tasks](https://docs.celeryq.dev/en/stable/userguide/periodic-tasks.html)) and add `beat` to `COMPOSE_PROFILES` in `docker/prod/.env`. The next `up` starts one beat. Never `--profile beat`: it replaces `COMPOSE_PROFILES`, and leaves PostgreSQL and Valkey out.

Once an hour or less often, use `crontab`, never seconds or a `timedelta`: beat forgets the last run when it restarts, so each deployment begins the interval again and a daily task might never run.

```python
CELERY_BEAT_SCHEDULE: dict[str, dict[str, object]] = {
    "expire-drafts": {
        "task": "orders.expire_drafts",
        "schedule": crontab(hour=3, minute=0),  # celery.schedules, in TIME_ZONE
    },
}
```
