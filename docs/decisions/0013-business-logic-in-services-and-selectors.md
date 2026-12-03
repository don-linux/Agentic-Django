# 0013. Business logic lives in services and selectors; the API framework stays in api/

- Status: Accepted
- Date: 2026-11-18
- Supersedes: [0005](0005-business-logic-in-services-and-selectors.md)

## Context

A rule written in a view serves only that view: the admin, a management command and a Celery task each need the same rules, and a view that both validates and writes is hard to test without HTTP.

## Decision

Writes are services and reads are selectors ([HackSoft Django Styleguide](https://github.com/HackSoftware/Django-Styleguide)): keyword-only, strictly typed functions that take plain values and model instances. Only `apps/<app>/api/`, `core/api/` and the tests under `tests/ninja/` import Django Ninja; routers are mounted in `config/api.py`. `lint-imports` enforces it. Domain errors are `core.exceptions.ApplicationError`, and the error body is built in `core.errors`, without the API framework. See [ARCHITECTURE.md#services-and-selectors](../ARCHITECTURE.md#services-and-selectors), [#strict-typing](../ARCHITECTURE.md#strict-typing) and [#import-contracts](../ARCHITECTURE.md#import-contracts).

## Consequences

- Services, selectors, models and their tests import nothing from Django Ninja, so the admin, commands and tasks call the same functions as the API.
- Views, the admin and commands get thinner; a rule that two of them need is written once.
- One more indirection for trivial endpoints.

## Alternatives

- Fat views and transport schemas: rejected, the admin, commands and tasks could not reuse the rules.
- Logic in model methods: kept for small invariants only (`clean()`, `save()` normalization); cross-model work belongs in services.
