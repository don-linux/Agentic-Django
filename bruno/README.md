# Bruno collection

Manual requests for trying the API in local development. No tests or assertions.

1. Start the dev stack: `docker compose -f docker/dev/compose.yaml up` ([docs/development.md](../docs/development.md)).
2. Open Mailpit at <http://localhost:8025> (`DOCKER_DEV_MAILPIT_UI_PORT`); verification and reset codes arrive there.
3. Open this folder in [Bruno](https://docs.usebruno.com/) 3 or newer and pick the `local` environment. Change `email` and `password` there if you like; match `baseUrl` to `DOCKER_DEV_DJANGO_PORT`.
4. Send the requests one by one, top to bottom: `01 Sign up` … `09 Reset password`. Leave `04 Me / 03 Delete account` for the end: it erases the account for good. Some ask for a value, such as the code from Mailpit; Bruno's runner skips those.

- The collection saves the session token that allauth returns in `sessionToken`, and every request that needs a session sends it as `X-Session-Token`.
- Some answers are 401 by design: `01 Sign up` and `01 Request a reset` (a flow is pending), `08 Log out` and `02 Reset password` (done; log in again). `02 Resend code` answers 429 within 10 seconds of the last code.
- `07 Change password` sets the new password you type; `09 Reset password` (logged out) sets `password` from the environment again, so `03 Log in` works afterwards.
