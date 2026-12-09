# Dynamic scan with OWASP ZAP

[OWASP ZAP](https://www.zaproxy.org/) runs against the production stack of `docker/prod`, behind the nginx sample of [NEXT-STEPS.md#nginx](NEXT-STEPS.md#nginx), with a self-signed certificate and secrets generated for the run. It finds what only shows up over HTTP: headers, cookies, error pages and how endpoints react to attack payloads.

## Run it

```bash
docker/zap/scan.sh [report-folder]     # needs docker, uv, python3 and openssl
```

The script, `docker/zap/scan.sh`, does this:

- Writes `docker/prod/.env` from the example with generated secrets and the host `api.zap.test`, and refuses to run if that file already exists. It generates the nginx config from the sample in `docs/NEXT-STEPS.md` and a self-signed certificate for that host.
- Builds the production image and starts the stack with Mailpit as the mail sink (`docker/zap/compose.yaml`, Compose project `zap`). No port is published: ZAP runs on the same network.
- Creates two throwaway users through signup and the emailed code, and a staff user for the admin and Swagger UI.
- Runs six scans with the official image `zaproxy/zap-stable`, pinned by tag and digest:

| Scan | Target | Kind |
| --- | --- | --- |
| `baseline-site` | `https://api.zap.test/` | passive, with the spider and the client spider |
| `baseline-admin` | the admin login | passive |
| `baseline-swagger` | `/api/v1/docs/`, as staff | passive |
| `api-ninja` | `docs/openapi.json`, with a user's `X-Session-Token` | active |
| `api-allauth-anonymous` | allauth's headless spec | active |
| `api-allauth-authenticated` | allauth's headless spec, with a user's `X-Session-Token` | active |

- Writes the HTML, JSON and text reports to the report folder, saves the stack log, and removes the stack, its volumes and `docker/prod/.env`.

The exit status is 0 when every alert is one of the documented ones in [`.zap/rules.tsv`](../.zap/rules.tsv), and 1 when a scan found an alert that file does not accept, or could not run. `-I` (ignore warnings) is not used.

allauth's spec is generated for the scan only, with `HEADLESS_SERVE_SPECIFICATION` turned on in a scratch process; the template does not serve it. Four operations are taken out of it before the active scan, because they would end the session or change the account the scan logs in with: logout, password change, token refresh and email deletion.

The active scans run with one thread per host and a pause between requests (`scanner.threadPerHost=1`, `scanner.delayInMs=120`): allauth and nginx rate-limit, and a flood would only measure the limits. The `{id}` path parameter is filled with the test user's id, so the user endpoints answer 200 instead of 404.

## Alerts

Every alert the scans raised, and what was done with it. `.zap/rules.tsv` lists the ones the scan accepts, with the same reasons; a rule that is not listed keeps ZAP's default, WARN, which fails the scan.

| Rule | Alert | Where | Verdict |
| --- | --- | --- | --- |
| 10055 | CSP: `style-src unsafe-inline` | admin pages | Real, fixed in `520541b`: `style-src 'self'` with a nonce ([Content Security Policy](security.md#content-security-policy)). |
| 10098 | Cross-domain misconfiguration (`Access-Control-Allow-Origin: *`) | `/static/` | Real, fixed in `e690609`: WhiteNoise no longer sends the header. |
| nginx version | `Server: nginx/<version>` | the `:80` redirect | Real, fixed in `9b1c1a9`: `server_tokens off` at the http level of the nginx sample, enforced by `scripts/checks/nginx_sample.py`. |
| 90022, 100000 | Application error (500) | `GET /_allauth/app/v1/auth/password/reset` | Real, fixed in `c64d04f`: a wrong reset code answers the same `400 incorrect_code` for a known and an unknown address ([api.md](api.md)). |
| Observation | No `Cache-Control: no-store` on a bodiless 405 | `GET /_allauth/app/v1/auth/reauthenticate`, signed in | Real: allauth marks only the answers of its own views, so a 405 from Django's `View` or a 404 for a path allauth does not route went out cacheable. `ApiNoStoreMiddleware` now covers `/_allauth/` as well as `/api/` ([api.md#caching](api.md#caching)). |
| 10003 | Vulnerable JS library: DOMPurify 3.2.6 | Swagger UI bundle | Real, low exposure, decision pending ([Swagger UI and DOMPurify](#swagger-ui-and-dompurify)). |
| 40018 | SQL injection | login, reauthenticate, password reset | False positive ([below](#sql-injection-on-the-rate-limited-auth-endpoints)). |
| 40014 | Persistent XSS in a JSON response | a user's `name` | False positive ([below](#persistent-xss-in-a-json-response)). |
| 10031 | User controllable HTML element attribute | admin login `next` | False positive: Django escapes the value, and checks `next` against the allowed hosts before any redirect. |
| 10096 | Timestamp disclosure | Swagger UI bundle, allauth session | False positive: constants inside the bundled Swagger UI, and the time of the caller's own login. |
| 100001 | Unexpected content type | redirects and empty answers | False positive: a `text/html` redirect (`/api` to `/api/`) or a bodiless 405, with `X-Content-Type-Options: nosniff` where Django answers. |
| 10109, 10111, 10112, 10104, 100000 | Modern web application, authentication request, session management, user agent fuzzer, client error | various | Informational: what ZAP learned about the site, not a weakness. |

### SQL injection on the rate-limited auth endpoints

ZAP's boolean test sends two payloads, `ZAP AND 1=1 --` and `ZAP AND 1=2 --`, and compares the answers. On the login, the reauthenticate and the password-reset endpoints the answers differ once the rate limit is reached: after 20 reset attempts a minute from one IP (`ACCOUNT_RATE_LIMITS`, `reset_password`), the endpoint answers `429` instead of `409`. Replayed by hand, 20 requests answered 409 and the next ones 429, whatever the payload. No SQL is built from user input (A05 in [owasp.md](owasp.md)). The `.zap/rules.tsv` line puts those three URLs out of scope for rule 40018 only; every other rule still scans them.

### Persistent XSS in a JSON response

ZAP stored `<script>alert(1);</script>` as a user's name and read it back in `GET /api/v1/users/{id}/`. That is the documented contract: `User.name` is free text kept as sent, and the API is JSON only ([data.md](data.md)). The answer is `application/json` with `nosniff`, and the places that render the name (the admin, the emails) escape it. ZAP itself marks the alert LOW confidence because the content type is not HTML.

## CSP in a browser

ZAP's passive rules read the CSP header, but only a browser shows whether a page breaks the policy. The admin and Swagger UI were opened in headless Chromium (25 admin pages, and Swagger with every operation expanded): no `style-src` violation after the nonce change. A `style` attribute injected on purpose was reported, so the check does detect violations. `core/tests/http/test_csp.py` pins the nonce on the admin's styles.

## Swagger UI and DOMPurify

Retire.js, inside ZAP, finds DOMPurify 3.2.6 in `swagger-ui-bundle.js`, which django-ninja 1.8.0 ships (Swagger UI 5.31.0), and lists advisories against it. It is a real outdated library, with low exposure here:

- The page is staff-only (`docs_decorator=staff_docs_required`, [security.md#content-security-policy](security.md#content-security-policy)).
- `script-src 'self'` stops a script injected from elsewhere from running.
- Swagger UI's default `queryConfigEnabled` is `false`, so a URL cannot feed it a configuration.

The options:

1. Wait for django-ninja to ship a newer Swagger UI. Nothing to maintain, and the finding stays until then.
2. Vendor a newer `swagger-ui-dist` (5.36.0 depends on DOMPurify 3.4.17 or later) as project static files that override Ninja's. It fixes the library now, and adds a file to update and to track for supply-chain risk.
3. Turn the docs page off in production (`docs_url=None`). It removes the exposure and the page.
4. Accept and document it: change the `.zap/rules.tsv` line for 10003 from WARN to IGNORE, with the reasons above.

Until that is decided, the line stays at WARN, so the scheduled scan reports it every week.

## CI

[`.github/workflows/zap.yml`](../.github/workflows/zap.yml) runs the script every Wednesday and when started by hand, never on a push or a pull request. It builds the image and runs about half an hour of scans, which would cost every pull request that time, and a dynamic scan finds regressions in deployed behaviour, which change less often than code. A red run is a heads-up, not a merge gate ([ci.md#zap](ci.md#zap)).
