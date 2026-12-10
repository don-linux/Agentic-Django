# Bruno collection

Manual requests for trying the API in local development. No tests or assertions.

1. Start the dev stack: `docker compose -f docker/dev/compose.yaml up` ([docs/development.md](../docs/development.md)).
2. Open Mailpit at <http://localhost:8025> (`DOCKER_DEV_MAILPIT_UI_PORT`); verification and reset codes arrive there.
3. Open this folder in [Bruno](https://docs.usebruno.com/) and pick the `local` environment. Change `email` and `password` there if you like; match `baseUrl` to `DOCKER_DEV_DJANGO_PORT`.
4. Run the folders top to bottom: `01 Sign up` … `09 Reset password`. Requests marked "code from Mailpit" or "from 04 Me" ask for that value.

- Sign up, verify, log in, change password and request a reset save the session token allauth returns in `sessionToken`; the other requests send it as `X-Session-Token`.
- Some answers are 401 by design: `01 Sign up` and `01 Request a reset` (a flow is pending), `08 Log out` and `02 Reset password` (done; log in again). `02 Resend code` answers 429 within 10 seconds of the last code.
- `07 Change password` sets the new password you type; `09 Reset password` (logged out) sets `password` from the environment again, so `03 Log in` works afterwards.
- Not in the API: deleting an account (staff use the admin or `docs/user-deletion.md`), or creating a user other than by signing up.
