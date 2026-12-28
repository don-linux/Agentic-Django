# User deletion

`User.delete()` and the queryset's `delete()` raise `ProtectedError` (the API answers 409 `protected`). Pick one of three levels:

| Level | Reversible | Keeps the row | Use it for |
| --- | --- | --- | --- |
| [Deactivate](#deactivate) | Yes | Yes | Suspensions, leavers |
| [Anonymize](#anonymize) | No | Yes | "Delete my account", erasure requests (GDPR): **the recommended erase** |
| [Hard delete](#hard-delete) | No | No | Test accounts and mistakes |

## Deactivate

- `apps.users.services.user_deactivate(user=...)`; `user_reactivate` undoes it.
- Sets `is_active = False` and deletes every session (API tokens, browser and admin cookies).
- A login with the right password gets the wrong-password answer (`400 email_password_mismatch`), so nobody learns the password is right.
- Admin: the "Deactivate selected users" action or the `is_active` box. Only a superuser can deactivate staff.
- The email stays reserved while the row exists.
- It is not an answer to "Delete my account": [Apple](https://developer.apple.com/support/offering-account-deletion-in-your-app/) refuses an app that only deactivates.

## Anonymize

The account's owner sends `POST /api/v1/users/me/delete-account/` with `{"password": "..."}`:

- 204: the data is erased and every session ended.
- 422 `incorrect_password`, or `too_many_login_attempts` after five wrong ones in five minutes.
- 409 `staff_account`: another administrator runs the command below.
- An account without a password ([OAuth](auth/README.md#oauth)) gets 422: before you add a provider, accept a recent sign-in instead.

[Apple](https://developer.apple.com/support/offering-account-deletion-in-your-app/) wants the deletion to start inside the app. [Google Play](https://support.google.com/googleplay/android-developer/answer/13327111) wants that and a public web page to ask for it. If the law makes you keep some data, tell the user which.

An operator:

```bash
python manage.py anonymize_user <public_id>                                # prompts for the email
python manage.py anonymize_user <public_id> --noinput --confirm <email>
```

The admin finds a user by email and shows the public id.

`user_anonymize`, in one transaction:

1. Deactivates the user.
2. Replaces the email in the admin history (`admin.LogEntry.object_repr`).
3. Deletes allauth email addresses and MFA authenticators.
4. Sets the email to `deleted-<public_id>@anonymized.invalid`, freeing the real one.
5. Clears `name` and `last_login`; sets an unusable password.

When you add personal data about users, extend `user_anonymize` to erase it in the same transaction, with a test. Logs, error reports, backups and third-party copies follow their own retention ([NEXT-STEPS.md#backups](NEXT-STEPS.md#backups)).

## Hard delete

```bash
python manage.py hard_delete_user <public_id>
```

- Rehearses the delete in a rolled-back transaction and lists rows per model, then asks for the email (`--noinput --confirm <email>` in scripts).
- The rehearsal fires `pre_delete`/`post_delete`: receivers with side effects outside the database must use `transaction.on_commit`.
- A `PROTECT` or `RESTRICT` foreign key stops it: reassign those rows or anonymize instead.
- Lost with the user: the admin history they wrote, their email addresses and MFA rows, and anything with `CASCADE` to users.
