# Cookbook

Code the template does not ship because nothing calls it yet ([DECISIONS.md#code-layout](../DECISIONS.md#code-layout)). Copy a recipe when a feature needs it, with the tests it lists.

| Recipe | Use it for |
| --- | --- |
| [background-report.md](background-report.md) | Work the client starts, gets `202 Accepted` for, and polls |
| [outbox.md](outbox.md) | Work that must survive a broker outage |
| [organizations.md](organizations.md) | Customers with several users: roles, invitations, sign-up by invitation |
| [private-files.md](private-files.md) | IDs, invoices, contracts: files only their owner reads |
| [idempotent-create.md](idempotent-create.md) | Orders, payments, stock movements a client may send twice |
| [append-only.md](append-only.md) | Ledgers, events, consent records: rows never corrected in place |
| [audit-log.md](audit-log.md) | Who changed what, and from which value |
| [encrypted-fields.md](encrypted-fields.md) | National IDs, tax IDs, third-party tokens at rest |
| [email-through-celery.md](email-through-celery.md) | Email with no secret that may wait |
