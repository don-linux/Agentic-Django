# Decisions

Short records of why the template is the way it is, one decision per file (a light [MADR](https://adr.github.io/madr/)). They exist so that a person or an agent who comes back months later does not undo a choice by accident. The rules themselves live in [AGENTS.md](../../AGENTS.md) and the area docs; a record links to them and keeps only the reasons and the rejected alternatives.

| # | Decision | Status |
| --- | --- | --- |
| [0001](0001-record-decisions.md) | Record decisions in `docs/decisions/` | Accepted |
| [0002](0002-accounts-through-allauth-headless.md) | Accounts go through django-allauth headless | Accepted |
| [0003](0003-public-uuidv7-ids.md) | The API exposes a UUIDv7 `public_id`, never the integer key | Accepted |
| [0004](0004-users-are-deactivated-not-deleted.md) | Users are deactivated or anonymized, not deleted | Accepted |
| [0005](0005-one-error-body.md) | One error body, `{"code", "detail"}`, not RFC 9457 | Accepted |
| [0006](0006-dependency-audit-is-required.md) | The dependency audit is a required check | Accepted |
| [0007](0007-bruno-runtime-variables.md) | Bruno scripts store values with `bru.setVar` | Accepted |
| [0008](0008-http-and-ninja-test-layout.md) | Tests split into `http/` and `ninja/` | Accepted |
| [0009](0009-business-logic-in-services-and-selectors.md) | Business logic lives in services and selectors; the API framework stays in `api/` | Accepted |
| [0010](0010-user-extends-abstractbaseuser-and-permissionsmixin.md) | `User` extends `AbstractBaseUser` and `PermissionsMixin`, not `AbstractUser` | Accepted |
| [0011](0011-typed-environment-with-pydantic-settings.md) | The environment is read through typed pydantic-settings classes | Accepted |
| [0012](0012-error-texts-come-from-the-code-that-raises-the-error.md) | Error texts come from the code that raises the error | Accepted |
| [0013](0013-the-api-accepts-exactly-what-its-contract-declares.md) | The API accepts exactly what its contract declares | Accepted |
| [0014](0014-the-schema-and-docs-are-ninja-s-own-views.md) | The schema and docs are Ninja's own views | Accepted |
| [0015](0015-options-allow-and-406-follow-django-and-rfc-9110.md) | OPTIONS, Allow and 406 follow Django and RFC 9110 | Accepted |
| [0016](0016-contract-details-the-template-keeps.md) | Contract details the template keeps, and why | Accepted |
| [0017](0017-request-fields-validate-strictly.md) | Request fields validate strictly | Superseded by [0023](0023-request-fields-validate-strictly.md) |
| [0018](0018-a-business-rule-never-answers-400.md) | A business rule answers 409, 403 or 404, never 400 | Superseded by [0024](0024-a-business-rule-never-answers-400.md) |
| [0019](0019-one-api-on-api-v1.md) | One API, on `/api/v1/`, with its contract as native OpenAPI 3.1.0 JSON | Superseded by [0025](0025-one-api-on-api-v1.md) |
| [0020](0020-preconditions-and-removed-operations.md) | A precondition is a required `If-Match`; a stale one is a 412, a removed operation a 410 | Superseded by [0022](0022-the-template-ships-no-helper-its-endpoints-do-not-use.md) |
| [0021](0021-three-type-checkers-each-for-what-only-it-checks.md) | Three type checkers, each for what only it checks: ty, mypy with the django-stubs plugin, and pyright | Accepted |
| [0022](0022-the-template-ships-no-helper-its-endpoints-do-not-use.md) | The template ships no helper that its own endpoints do not use | Accepted |
| [0023](0023-request-fields-validate-strictly.md) | Request fields validate strictly | Accepted |
| [0024](0024-a-business-rule-never-answers-400.md) | A business rule answers 409, 403 or 404, never 400 | Accepted |
| [0025](0025-one-api-on-api-v1.md) | One API, on `/api/v1/`, with its contract as native OpenAPI 3.1.0 JSON | Accepted |

## Writing one

- Copy [template.md](template.md) to `NNNN-short-title.md` with the next number, and add a row above.
- Write it in the pull request that makes the decision. Keep it under a page: context, decision, consequences, alternatives.
- Never rewrite an accepted record's decision. A new decision that replaces one gets its own file; set the old one's status to `Superseded by NNNN` and change its row. The wording may be corrected when the decision does not change: a stale name, a typo, or a sentence that narrates how the template was built instead of why.
- Write for the person who copies the template: no names, no dated narrative of who did what, no pull request or session references. The Date field carries the date.
- Before changing something a record covers, read the record. If the reason no longer holds, supersede the record in the same pull request.
