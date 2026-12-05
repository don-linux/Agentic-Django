# Hard delete a user

Irreversible: the user row and every row that cascades from it are deleted. Use it only for test accounts and mistakes; for an erasure request, [anonymize](anonymize.md) instead.

It is a management command for an operator with shell access, the only code path that removes a user:

```bash
python manage.py hard_delete_user <public_id>
```

The command first rehearses the delete: it runs `UserQuerySet.hard_delete()`, which is Django's `QuerySet.delete()`, in a transaction that it rolls back, and lists the rows deleted per model. Then it asks you to type the user's email; in a script, pass `--noinput --confirm <email>`. In one transaction it signs the user out everywhere, scrubs the email from the admin history and deletes the rows. If that delete removes other rows than the ones listed, because a row was added or removed while you read the list, the command stops and nothing is deleted. Any failure leaves the user as they were.

The rehearsal really deletes before it rolls back, so `pre_delete` and `post_delete` receivers run for every row in the list. A receiver that acts outside the database (a cache, a file, a task, an email) must defer that work with `transaction.on_commit`, as `core.tasks.enqueue_on_commit` does: a rollback discards it. A `DB_CASCADE` foreign key sends no signals and its rows are not counted in the list (Django's `QuerySet.delete()`).

What a hard delete loses, beyond the user:

- The Django admin history the user wrote (`admin.LogEntry.user` cascades). The history other admins wrote about the user, its email addresses and authenticators stays, with the email replaced by `deleted-<public_id>@anonymized.invalid`.
- The user's allauth email addresses and MFA authenticators.
- Anything a project later points at users with `CASCADE`.

A foreign key with `PROTECT` or `RESTRICT` stops the command with an error that names it: delete or reassign those rows first, or anonymize the user instead.
