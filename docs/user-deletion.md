# User deletion

`User.delete()` and the queryset's `delete()` raise `ProtectedError` (the API answers 409 `protected`). Pick one of three levels:

| Level | Reversible | Keeps the row | Use it for |
| --- | --- | --- | --- |
| [Deactivate](#deactivate) | Yes | Yes | "Delete my account", suspensions, leavers |
| [Anonymize](#anonymize) | No | Yes | Erasure requests (GDPR): **the recommended erase** |
| [Hard delete](#hard-delete) | No | No | Test accounts and mistakes |

## Deactivate

- `apps.users.services.user_deactivate(user=...)`; `user_reactivate` undoes it. No self-service endpoint ships.
- Sets `is_active = False` and deletes every session (API tokens and admin sessions, database and Valkey).
- A login with the right password gets the wrong-password answer (`400 email_password_mismatch`), so nobody learns the password is right.
- Admin: the "Deactivate selected users" action or the `is_active` box. Only a superuser can deactivate staff.
- The email stays reserved while the row exists.

## Anonymize

```bash
python manage.py anonymize_user <public_id>                                # prompts for the email
python manage.py anonymize_user <public_id> --noinput --confirm <email>
```

`user_anonymize`, in one transaction:

1. Deactivates the user.
2. Replaces the email in the admin history (`admin.LogEntry.object_repr`).
3. Deletes allauth email addresses and MFA authenticators.
4. Sets the email to `deleted-<public_id>@anonymized.invalid`, freeing the real one.
5. Clears `name` and `last_login`; sets an unusable password.

It also runs by itself on an unused account whose address someone else verified ([auth/threat-model.md#squatted-addresses](auth/threat-model.md#squatted-addresses)).

When you add personal data about users, extend `user_anonymize` to erase it in the same transaction, with a test. Logs, error reports, backups and third-party copies follow their own retention ([NEXT-STEPS.md#backups](NEXT-STEPS.md#backups)).

## Hard delete

```bash
python manage.py hard_delete_user <public_id>
```

- Rehearses the delete in a rolled-back transaction and lists rows per model, then asks for the email (`--noinput --confirm <email>` in scripts).
- Stops without deleting if the real delete removes other rows than the list.
- The rehearsal fires `pre_delete`/`post_delete`: receivers with side effects outside the database must use `transaction.on_commit`.
- A `PROTECT` or `RESTRICT` foreign key stops it: reassign those rows or anonymize instead.
- Lost with the user: the admin history they wrote, their email addresses and MFA rows, and anything with `CASCADE` to users.
