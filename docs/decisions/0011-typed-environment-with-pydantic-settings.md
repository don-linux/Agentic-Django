# 0011. The environment is read through typed pydantic-settings classes

- Status: Accepted
- Date: 2026-11-22

## Context

The settings modules read the process environment. Read by string lookups, a variable's name is a plain string in a call: neither type checker knows which variables the settings read, nor the type of what comes back. A lax parser also hides mistakes: a boolean that is neither true nor false, a secret that starts with `$`, a list item with spaces around it. Production must refuse each of them at startup, and the error must name the variable without printing its value.

## Decision

Each settings module reads its variables through one pydantic-settings class in `config/settings/env.py`. `BaseEnv` is for `base.py`, and `LocalEnv`, `TestEnv` and `ProductionEnv` are for the modules of the same name.

- **What a class holds:** only what its own module reads. A variable that two modules read with different rules is declared in both.
- **Names:** a field is named exactly like its variable, and names are case-sensitive.
- **Errors:** `read_env()` turns every missing or invalid variable into one `ImproperlyConfigured`. It names each variable and never prints a value.
- **Guards:** `config/settings/guards.py` does not change. The guards still receive plain values.
- **Other parsers:** dj-database-url parses `DATABASE_URL`. Local settings load the root `.env` with python-dotenv, without `${VAR}` expansion.

The rules are in [docs/settings.md#environment-variables](../settings.md#environment-variables) and [AGENTS.md](../../AGENTS.md#security-email-and-files).

## Consequences

**What it gives:**

- pyright and mypy see the type of every value the settings read, with no local stubs.
- Every variable is a field. `scripts/checks/env_reference.py` reads the classes, and fails if a settings module reads `os.environ` directly.
- Startup is strict. A boolean must be one of `true/false/1/0/yes/no/on/off/t/f/y/n`, a value is never expanded from another variable, list items are stripped, and every problem is reported at once.

**What it costs:**

- Three runtime dependencies besides pydantic: pydantic-settings, python-dotenv and dj-database-url.
- A `DATABASE_URL` entry carries `CONN_MAX_AGE`, `CONN_HEALTH_CHECKS` and `DISABLE_SERVER_SIDE_CURSORS`, all at Django's defaults, as dj-database-url builds it.

**What must not be undone without a new record:**

- Reading the environment by string lookups in settings.
- A `.env` source or a secrets directory on any class: production must never read a stray `.env` file. A secrets directory that the deploy names is allowed by [0024](0024-secrets-may-come-from-files.md).

## Alternatives

- **django-environ, with local stubs.** It ships no type information, so the stubs would be a permanent workaround checked with `stubtest` on every release. Its parsing hides mistakes: `env.bool` returns False for any word it does not know, an empty value included, and True for "ok"; a value that starts with `$` is replaced by the variable it names, so a generated secret that starts with `$` is lost, and the error for a missing variable prints part of the secret; `env.list` keeps the spaces around items.
- **One class per area** (database, Valkey, email). It is closer to the docs, but production would need a subclass per area to make its variables required. That means more classes, with no gain for someone reading one module.
- **Production guards as Pydantic validators.** Every guard's error type would change, and so would the tests that pin them. The guards already receive typed values.
- **Subclasses of `BaseEnv`.** pyright rejects a subclass field that drops the base field's default, and `VALKEY_URL` is required only in production. So each class stands alone, on a shared configuration base.
- **Replicate django-environ's parsing exactly.** That is more custom code, kept only to preserve behaviour that hides configuration mistakes.
