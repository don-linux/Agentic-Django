# Typing

Three checkers run in `scripts/check.sh lint`, each for what only it checks ([DECISIONS.md#tooling](DECISIONS.md#tooling)). On the host: `uv run ty check`, `uv run --env-file .env mypy .` and `uv run pyright`.

- **ty** (`[tool.ty]`): whole repository. Reads only `# ty: ignore[rule]`. On `apps/*/api/`, `core/api/` and `core/sentry.py` it also refuses `unsound-return` and `missing-type-argument`. ([ty: Django](https://docs.astral.sh/ty/features/third-party/django/))
- **mypy** with the django-stubs plugin (`[tool.mypy]`): whole repository, and the rest of `--strict` on the domain layer ([ARCHITECTURE.md#strict-typing](ARCHITECTURE.md#strict-typing)). The only one that knows settings, ORM lookups and `pk`.
- **pyright** (`[tool.pyright]`): only `apps/**/api`, `core/api` and `core/sentry.py`, in [strict mode](#strict-api): no `Unknown` type. It also reads `# pyright: ignore[rule]` only.
- **ruff** `ANN` rules catch a missing annotation before the checkers run.

## What each one catches

| Mistake | ty | mypy + plugin | pyright (API scope) |
| --- | --- | --- | --- |
| Wrong attribute, `None` not checked, wrong return type | yes | yes | yes |
| Method on a model field (`obj.public_id.upper()`) | with the [field annotation](#model-field-annotations) | yes | with the field annotation |
| Parameter without annotation | no (ruff `ANN` does) | yes | yes |
| Generic without type arguments (`-> list`) | API scope | domain scope | yes |
| `Unknown` from an untyped library (allauth call, decorator, base class) | no | no | **only pyright** |
| Lambda or variable of unknown type | no | no | **only pyright** |
| Read of a `NotRequired` key without a check | no | no | **only pyright** |
| `except` clause that can never run | no | no | **only pyright** |
| Call to a `@deprecated` overload (`@contextmanager` on `-> Iterator[T]`) | yes | no | yes |
| `Any` returned where a type is promised | API scope | domain scope | no (explicit `Any` is not `Unknown`) |
| Frozen Pydantic field assigned | yes | no | no |
| Unknown setting, ORM lookup on a missing field | no | yes | no |

pyright runs only on the API scope: outside it `NotRequired` reads and unreachable `except` clauses go unchecked, a choice [DECISIONS.md#tooling](DECISIONS.md#tooling) records. The rows come from hand mutants run against the three checkers.

## Overrides

Every overriding method carries `typing.override` (`@override` above other decorators, below `@property`). A hook renamed upstream then fails the checkers instead of never running.

## Deprecated APIs

A call to a [PEP 702](https://peps.python.org/pep-0702/) `@deprecated` API fails the checkers. Replace it; never suppress.

## Suppressions

- Fix the type first: `isinstance`, an annotation, a declared reverse accessor, `cast()` for a library returning `Any`.
- If a suppression is unavoidable, it names its rule (`# ty: ignore[rule]`, `# type: ignore[code]`, `# pyright: ignore[rule]`; mypy's first when a line needs several); blanket and unused ones fail ruff and the checkers.
- `ANN401` refuses `Any` parameters and returns: use `object`, a `ParamSpec`, or `TypedDict` + `Unpack`.
- `scripts/checks/suppressions.py` counts every `noqa`, type-checker ignore, linter directive, skipped or deselected test, per-file-ignores rule, file exclusion and explicit production `Any` against [suppressions-allowed.txt](../scripts/checks/suppressions-allowed.txt). A count may only go down, and an entry that is no longer needed fails too.

### Permanent

| Workaround | Where | Why |
| --- | --- | --- |
| `core/api/auth.py` in pyright `standard` mode | `[tool.pyright]` `strict` omits it | allauth ships no types (`reportMissingTypeStubs`); a local stub would duplicate its API |
| `F403` | `config/settings/{local,production,test}.py` | Django reads settings as module globals |
| `S104` | `config/settings/local.py` | A Host header value, not a bind |
| `N801` | `core/api/auth.py` `cookieAuth` | Ninja names the OpenAPI scheme after the class |
| `INP001`, `S108` | `docker/prod/gunicorn.conf.py` | Read by path; heartbeat file on `/dev/shm` |
| `S101`, `S105`, `S106`, `S603` | tests | pytest asserts, fake credentials |
| `COM812` | `lint.ignore` | [Conflicts with the formatter](https://docs.astral.sh/ruff/formatter/#conflicting-lint-rules) |
| `ARG001`–`ARG003` | files listed in `pyproject.toml` | The framework passes the argument by name (error handlers, password validators, pytest fixtures, Ninja `request`) |
| `*/migrations/*.py` | `extend-exclude` | Generated; django-migration-linter checks them |
| `Any` | `core/api/negotiation.py`, `core/api/parsers.py` | Ninja and Pydantic type the value as `Any`; narrowed where it is read |

## Strict API

- pyright `strict` covers `apps/*/api/`, `core/api/` (module by module) and `core/sentry.py`; `scripts/checks/type_checker_scopes.py` fails when a glob matches nothing, a module is missing, or pyright and ty cover different files.
- Strict reports `Unknown` (a generic without arguments, a value from an untyped library), not explicit `Any`; ty adds `unsound-return` and `missing-type-argument` on the same paths (`[[tool.ty.overrides]]`), not on the domain, where `objects` is `Manager[Unknown]` to ty.
- A Pydantic validator's raw input is `Any`: annotate `object` and narrow with a `TypeIs` guard, not `cast()` (`_is_mapping` in `core/api/schemas.py`).
- Read a Ninja context as `dict[str, object] | None` and narrow (`UserOut.resolve_url`).

## Model field annotations

Every model field carries its django-stubs generic type; without it ty sees `Unknown`. `scripts/checks/field_annotations.py` enforces it.

```python
name: CharField[str | int | Combinable, str] = CharField(max_length=255)
owner: ForeignKey[User | Combinable, User] = ForeignKey(User, on_delete=PROTECT)
```

Nullable: add `| None` to both arguments.

## Upstream workarounds

Review on every django-stubs, Django Ninja or ty upgrade.

### Tracked upstream

| Workaround | Remove when |
| --- | --- |
| Field annotations and their check | django-stubs ships [#3763](https://github.com/typeddjango/django-stubs/pull/3763) |
| `cookieAuth` overrides `__call__` (`core/api/auth.py`) | Ninja fixes [#1464](https://github.com/vitalik/django-ninja/issues/1464) |
| `UserUpdateIn.name` with `reject_null` (`apps/users/api/views.py`) | Ninja fixes [#1655](https://github.com/vitalik/django-ninja/issues/1655) |
| Per-request throttle copies (`core/api/throttling.py`) | Ninja ships [#1857](https://github.com/vitalik/django-ninja/pull/1857) |

### Django Ninja mechanisms

Where the template relies on Ninja behaviour beyond its guide. Ninja is pinned with `==`; rerun these tests on every upgrade:

- Session auth tries `X-Session-Token` first, so token requests skip CSRF (`core/tests/http/test_csrf_and_credentials.py`).
- `ApiContractMiddleware` answers HEAD, OPTIONS and 405 for every route ([api.md#head-options-and-405](api.md#head-options-and-405)).
- Throttles keep per-request state in a `ContextVar` (`core/tests/ninja/test_throttle_state.py`).
- Parser errors keep a 415 through `__cause__` (`core/tests/ninja/test_parsers.py`).
- A plain `HttpError` maps to its status's code (`core/tests/ninja/test_http_error_codes.py`); grep Ninja for new `HttpError(` sites.
- Validation `loc` drops Ninja's source prefix (`core/tests/ninja/test_validation_shape.py`).
- Schema and docs views are found by URL name (`core/tests/ninja/test_not_acceptable.py`).
