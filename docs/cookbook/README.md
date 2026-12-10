# Cookbook

Code the template does not ship because nothing calls it yet ([DECISIONS.md#code-layout](../DECISIONS.md#code-layout)). Copy a recipe when a feature needs it, with the tests it lists.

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
| [post-quantum.md](post-quantum.md) | What to pick for new encryption and signatures |
