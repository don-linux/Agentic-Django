# 0023. No Swagger UI page in production

- Status: Accepted
- Date: 2026-12-09

## Context

[0014](0014-the-schema-and-docs-are-ninja-s-own-views.md) serves Ninja's Swagger UI page to staff. The page loads the Swagger UI bundle that django-ninja ships and pins (Swagger UI 5.31.0 in django-ninja 1.8.0), and that bundle carries DOMPurify 3.2.6, which has published XSS advisories. The latest `swagger-ui-dist` (5.36.0) still bundles a DOMPurify with an open advisory (fixed in DOMPurify 3.5.0), so the project cannot choose a bundle without known issues; it can only choose when to fall behind. OWASP ASVS 5.0 requirement 13.4.5 (level 2) asks that documentation for internal APIs is not exposed unless that is intended. Clients do not need the page: the contract is `docs/openapi.json`, and Bruno and Swagger UI run against it locally.

## Decision

- **Production serves no Swagger UI page.** `API_DOCS_URL` is `"/docs/"` in `config/settings/base.py` and `None` in `config/settings/production.py`, and `core.api.api` passes it as Ninja's `docs_url`. With `docs_url=None` Ninja registers no page and keeps the schema ([Ninja: hiding or disabling the docs](https://django-ninja.dev/guide/openapi/#hiding-or-disabling-the-docs)).
- **The schema stays.** `/api/v1/schema/` is still served to staff in production, as 0014 describes.
- **Development and tests keep the page,** at `/api/v1/docs/`, staff only.

## Consequences

- `core/tests/test_production_api_docs.py` fails if production mounts the page or stops mounting the schema.
- The weekly ZAP scan no longer scans a Swagger page; a vulnerable JavaScript library on any other page fails it ([zap.md](../zap.md)).
- A project that wants the page in production sets `API_DOCS_URL` there and takes on the bundle's advisories, by vendoring a newer `swagger-ui-dist` or accepting them in `.zap/rules.tsv`, in a new record.

## Alternatives

- **Vendor a newer `swagger-ui-dist`** as project static files that override Ninja's. Rejected: even the newest bundle has an open DOMPurify advisory, and the vendored file is one more dependency to track by hand.
- **Accept the finding in `.zap/rules.tsv`.** Rejected: it keeps a known vulnerable library on a page that staff sessions open.
- **Wait for django-ninja to update the bundle.** Rejected: the page stays exposed until then, and the next advisory starts the wait again.
