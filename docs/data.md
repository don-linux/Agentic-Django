# Data

The data recipes live in [cookbook/](cookbook/README.md): the template ships none of their code, models, migrations or dependencies.

## Recipe: append-only tables

Rows that are never corrected in place (ledgers, events, consent records), guarded by the model, the admin and a database trigger: [cookbook/append-only.md](cookbook/append-only.md).

## Recipe: admin audit log

Who changed what in the admin, in an append-only table: [cookbook/audit-log.md](cookbook/audit-log.md).

## User name

`User.name` is a free-text `CharField`: it accepts line breaks and HTML, stored as sent (the API neither trims nor converts it). Nothing renders it as HTML (the API is JSON only and emails are plain text), but escape it wherever a project shows it in markup or puts it in a header.
