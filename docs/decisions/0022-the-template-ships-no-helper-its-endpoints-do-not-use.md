# 0022. The template ships no helper that its own endpoints do not use

- Status: Accepted
- Date: 2026-12-04
- Supersedes: [0020](0020-preconditions-and-removed-operations.md)

## Context

A project copies the template and keeps its code. Every module the template ships is code the project reads, type-checks, upgrades and keeps covered, and its tests run in every build. A helper for a case that no endpoint, setting or check of the template has is tested only against itself: its tests prove the helper, not the template, and they never meet the endpoint that will call it. It also decides ahead of time what a project should decide with its own data: where the version behind an ETag comes from, which reads to cache and how to drop them, how private files are stored and served.

[0020](0020-preconditions-and-removed-operations.md) shipped preconditions and deprecation in core because every project would write them. The same argument covers other cases: cursor pagination, upload helpers and a private storage, a helper that turns a duplicate's `IntegrityError` into a 409, a cache for selectors, cached page counts, and request types for integers, dates, decimals, integer choices and free-text query parameters. None of them has an endpoint in the template.

## Decision

- **The template ships what its own endpoints, settings and checks use.** A helper for a case none of them has is not shipped. The area doc describes the case, the pitfalls it brings and the rule a project's code follows; the project writes the helper, with its tests and a conformance run, in the pull request of the first endpoint that needs it.
- Today that means:
  - **Preconditions:** no ETag or `If-Match` helper.
  - **Deprecation:** the schema marks a deprecated operation or field; nothing sets response headers or answers 410 after a sunset date ([api.md#deprecating-endpoints-and-fields](../api.md#deprecating-endpoints-and-fields), [0019](0019-one-api-on-api-v1.md)).
  - **Pagination:** page numbers only; cursor and limit-offset pagination are Ninja's ([api.md#pagination](../api.md#pagination)).
  - **Files:** no upload helpers and no private storage; the `default` storage is public ([files.md#names](../files.md#names)).
  - **Duplicates:** the service checks and raises `ApplicationError` (409 by default); nothing turns the constraint's `IntegrityError` into a 409 ([api.md#duplicates](../api.md#duplicates), [0018](0018-a-business-rule-never-answers-400.md)).
  - **Caching:** no cached reads and no cached page counts; Valkey holds sessions, throttles, rate limits and the broker ([ARCHITECTURE.md#caching](../ARCHITECTURE.md#caching)).
  - **Model base:** no `core.models`; the first domain model adds `BaseModel` ([cookbook/base-model.md](../cookbook/base-model.md)), since `User` declares its own fields ([0010](0010-user-extends-abstractbaseuser-and-permissionsmixin.md)).
  - **Request types:** `storable_text`, which every `InputSchema` calls. A datetime, a UUID in a body, an integer, a date, a decimal or an integer choice gets its type with its first field; `UTCDateTime` and `PublicId` are a recipe ([cookbook/request-types.md](../cookbook/request-types.md)) ([api.md#field-types](../api.md#field-types), [0017](0017-request-fields-validate-strictly.md)).
- **The error codes stay.** `gone` (410) and `precondition_failed` (412) stay registered in `core/errors.py` and in the status map of `core/api/exceptions.py`, so an `HttpError(410)` or `HttpError(412)` that a project raises gets the documented body ([api.md#error-codes](../api.md#error-codes)).
- **The conformance test accepts, for a valid request, what schemathesis accepts,** written out in `core/tests/conformance.py`, and nothing per operation. A project whose operation can answer 410 or 412 accepts that status for that operation ([api.md#contract-conformance](../api.md#contract-conformance)).

## Consequences

- Every test of the suite protects behaviour the template has, and an upgrade of Ninja, Django or Pydantic touches only code that something calls.
- The first endpoint of a project that needs one of these cases costs more: its helper, tests and docs come with it. The area docs keep the pitfalls each one must handle.
- CORS exposes only `Location` and `Retry-After`.
- Shipping one of these helpers again, without an endpoint of the template that uses it, needs a new record.

## Alternatives

- **Keep the helpers, as [0020](0020-preconditions-and-removed-operations.md) did for preconditions and deprecation.** Rejected: no endpoint calls them, so their tests prove only themselves, and every project carries their code, docs, CORS headers and conformance exceptions.
- **Ship them as an optional module that no setting loads.** Rejected: code that nothing calls drifts from the dependencies it uses, and a project still has to read it to know whether it fits.
- **Drop the codes `gone` and `precondition_failed` too.** Rejected: the error table is part of the contract, and a project that answers 410 or 412 needs a registered code for it.
