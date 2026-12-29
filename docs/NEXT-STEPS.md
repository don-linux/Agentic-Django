# Next steps

The checklist after you copy this template, in order.

## After the copy

1. **Create the repository.** On GitHub, *Use this template*. A clone keeps the template's history and remote: start your own with `rm -rf .git && git init -b main`.
2. **Personalize the placeholders**: run the `personalize-django-template` skill (`project`, `Project`, `project-name`, `example.com`, `project_db`).
3. **Fill in [CONTRIBUTING.md](../CONTRIBUTING.md) and [SECURITY.md](../SECURITY.md)**: replace every `<placeholder>` with how your team works and who answers a security report.
4. **Start the stack** ([development.md](development.md#start)). On Linux, if `id -u` or `id -g` is not 1000, set `HOST_UID` and `HOST_GID` in `docker/dev/.env` first.
5. **Install the Git hooks** ([development.md#pre-commit](development.md#pre-commit)).
6. **Try the account flow** with the [Bruno collection](../bruno/README.md), top to bottom.
7. **Write your domain invariants** in `AGENTS.md` before creating domain apps.
8. **Drop what your product does not need.** `/api/v1/users/` and `/api/v1/users/{user_id}/` show each user only themselves: they are the worked example of a paginated, scoped resource. Once an endpoint of yours takes that role, delete them, with their tests in `apps/users/tests/http/` and the `user_id` of `OWNED_IDS` in `core/tests/test_openapi_conformance.py`; `/users/me/` stays.

## GitHub

1. **Push and let CI run** ([ci.md](ci.md)). It needs no secrets. Never commit `docker/prod/.env`.
2. **Protect `main`** with the required checks ([ci.md#required-checks](ci.md#required-checks)).
3. **Turn on Dependabot alerts and security updates** (Settings → Code security), so new advisories reach you between pushes ([GitHub: Dependabot alerts](https://docs.github.com/en/code-security/dependabot/dependabot-alerts/configuring-dependabot-alerts)).
4. **Turn on private vulnerability reporting** (Settings → Code security), the channel `SECURITY.md` points to ([GitHub: private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/working-with-repository-security-advisories/configuring-private-vulnerability-reporting-for-a-repository)).

## Production

1. **Size the server** ([deploy.md#capacity](deploy.md#capacity)) and check that its clock is synchronized (`timedatectl status`): authenticator codes depend on it.
2. **Start the stack** ([deploy.md#start](deploy.md#start)). The origins of your frontend: [clients.md](clients.md).
3. **Put nginx in front** ([deploy.md#nginx](deploy.md#nginx)).
4. **Prove email works** ([email.md#provider-checklist](email.md#provider-checklist)).
5. **Schedule the backups, the session cleanup and the health ping** ([deploy.md#backups](deploy.md#backups), [deploy.md#expired-sessions](deploy.md#expired-sessions), [deploy.md#monitoring](deploy.md#monitoring)), and restore a backup once.
6. **Raise HSTS** once HTTPS works everywhere ([security.md#hsts](security.md#hsts)).
7. **Turn on error tracking** ([security.md#error-tracking](security.md#error-tracking)).
