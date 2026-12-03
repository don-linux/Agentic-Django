# 0012. Tests split into http/ and ninja/

- Status: Accepted
- Date: 2026-11-18
- Supersedes: [0007](0007-http-and-drf-test-layout.md)

## Context

A test either checks what a client sees over HTTP, or checks a piece of Django Ninja (a schema, a router, an exception handler, a paginator). A Ninja upgrade may change the second kind of test; a change to the first kind is a change to the contract. Mixed in one module, the two cannot be told apart.

## Decision

`tests/http/` holds the HTTP contract: literal paths through `django.test.Client`, no Ninja import. `tests/ninja/` holds tests of Django Ninja itself. Everything else is framework-neutral. `core/tests/test_test_layout.py` enforces it, and `conftest.py` marks tests `http` or `ninja` by path. See [development.md#test-layout](../development.md#test-layout).

## Consequences

- An assertion under `tests/http/` is never changed to make a test pass after a framework or dependency change; only the client or the setup may change. A failure there is a change in the contract.
- A Ninja upgrade that changes behaviour changes tests under `tests/ninja/` and `core/tests/ninja/fixtures.py`, never an assertion under `tests/http/`.
