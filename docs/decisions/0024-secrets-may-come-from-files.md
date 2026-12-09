# 0024. Settings may read secrets from files in a directory the deploy names

- Status: Accepted
- Date: 2026-12-09

## Context

[0011](0011-typed-environment-with-pydantic-settings.md) reads every setting from the process environment and rules out a secrets directory, so that production never reads a stray file. An environment variable is visible to everything that can inspect the container (`docker inspect`, `/proc/<pid>/environ`, a crash report that dumps the environment), and it is inherited by every child process. Docker Compose and Kubernetes can instead mount each secret as a file, under `/run/secrets/<name>` in Compose ([Docker: secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/)). OWASP's Secrets Management Cheat Sheet prefers a mounted file to an environment variable for the same reasons ([OWASP: secrets management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)). pydantic-settings reads such files, one value per file named like the field ([pydantic-settings: secrets](https://docs.pydantic.dev/latest/concepts/pydantic_settings/#secrets)).

## Decision

- **Opt-in by name.** `config/settings/env.py` adds pydantic-settings' secrets source only when `DJANGO_SECRETS_DIR` names a directory. There is no default directory, so nothing is read from a file that the deploy did not point at, as 0011 requires.
- **Same names.** A file is named exactly like its variable (`DJANGO_SECRET_KEY`), and the value goes through the same validation and production guards.
- **One place per variable.** A variable set both in the environment and as a file is refused by name. pydantic-settings would let the environment win, so a leftover line in `.env` would hide a rotated secret without a sign.
- **A wrong directory stops startup.** pydantic-settings only warns about a directory that does not exist; then every secret in it would be missing, or a weak default would be used.

How to use it: [security.md#secret-files](../security.md#secret-files).

## Consequences

- `core/tests/test_settings_env.py` covers a value read from a file, the base settings reading files too, the refusal of a variable set twice, of a missing directory, and that nothing is read without `DJANGO_SECRETS_DIR`.
- `scripts/checks/env_reference.py` allows `env.py` to read `DJANGO_SECRETS_DIR` directly, as `_env_file.py` reads `DJANGO_ENV_FILE`.
- The template's Compose file still passes `docker/prod/.env`. The PostgreSQL and Valkey services read their passwords from it, so those two stay in `.env`; the secrets only Django reads can move to files.

## Alternatives

- **`*_FILE` variables** (`DJANGO_SECRET_KEY_FILE=/run/secrets/key`), as the official PostgreSQL image does. Each secret needs a second variable and its own reading code, and both could be set at once; pydantic-settings already reads a directory with the same names.
- **A fixed `/run/secrets` directory.** It is read whenever it exists, so a file mounted for another tool could become a setting, and pydantic-settings warns on every start without it.
