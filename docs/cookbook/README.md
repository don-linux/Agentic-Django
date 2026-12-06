# Cookbook

Code the template does not ship, because nothing in it calls that code yet ([ADR 0022](../decisions/0022-the-template-ships-no-helper-its-endpoints-do-not-use.md)). Copy a recipe into a project when it needs it, with the tests the recipe lists. `scripts/checks/removed_support.py` stops the parts that were once shipped from coming back by accident: copy them from here instead.

| Recipe | Use it for |
| --- | --- |
| [base-model.md](base-model.md) | The first domain model: `public_id`, `created_at`, `updated_at` |
| [request-types.md](request-types.md) | UTC datetimes and hyphenated UUIDs in a request body |
| [background-report.md](background-report.md) | Work the client starts, gets `202 Accepted` for, and polls |
| [outbox.md](outbox.md) | Work that must survive a broker outage |
| [append-only.md](append-only.md) | Ledgers, events, consent records: rows never corrected in place |
| [audit-log.md](audit-log.md) | Who changed what in the admin |
| [encrypted-fields.md](encrypted-fields.md) | National IDs, tax IDs, third-party tokens at rest |
| [email-through-celery.md](email-through-celery.md) | Email with no secret that may wait |
| [post-quantum.md](post-quantum.md) | What quantum computers break, what the template already uses safely, and what to pick for new encryption and signatures |
