# Typing

Three checkers run in `scripts/check.sh lint`, each for what only it checks ([DECISIONS.md#tooling](DECISIONS.md#tooling)). On the host: `uv run ty check`, `uv run pyrefly check` and `uv run --env-file .env mypy .`.

- **ty** (`[tool.ty]`): whole repository. Reads only `# ty: ignore[rule]`. On `apps/*/api/`, `core/api/` and `core/sentry.py` it also refuses `unsound-return` and `missing-type-argument`. ([ty: Django](https://docs.astral.sh/ty/features/third-party/django/))
- **pyrefly** (`[tool.pyrefly]`): whole repository, preset `default`, Python 3.14. Reads only `# pyrefly: ignore[rule]`. On `apps/*/api/`, `core/api/` and `core/sentry.py` a sub-config turns the unknown-type rules on ([strict API](#strict-api)). ([pyrefly configuration](https://pyrefly.org/en/docs/configuration/))
- **mypy** with the django-stubs plugin (`[tool.mypy]`): whole repository, and the rest of `--strict` on the domain layer ([ARCHITECTURE.md#strict-typing](ARCHITECTURE.md#strict-typing)). The only one that knows settings, ORM lookups and `pk`.
- **ruff** `ANN` rules catch a missing annotation before the checkers run.

## What each one catches

| Mistake | ty | mypy + plugin | pyrefly (API scope) |
| --- | --- | --- | --- |
| Wrong attribute, `None` not checked, wrong return type | yes | yes | yes |
| Method on a model field (`obj.public_id.upper()`) | with the [field annotation](#model-field-annotations) | yes | with the field annotation |
| Parameter without annotation | no (ruff `ANN` does) | yes | no (ruff `ANN` does) |
| Generic without type arguments (`-> list`) | API scope | domain scope | yes |
| `Unknown` from an untyped call or decorator | no | no | **only pyrefly** |
| Lambda or variable of unknown type | no | no | **only pyrefly** |
| Read of a `NotRequired` key without a check | no | no | **only pyrefly** |
| `except` clause that can never run | no | no | **only pyrefly** |
| Call to a `@deprecated` overload (`@contextmanager` on `-> Iterator[T]`) | yes | no | yes |
| `Any` returned where a type is promised | API scope | domain scope | no (explicit `Any` is not `Unknown`) |
| Frozen Pydantic field assigned | yes | no | no |
| Unknown setting, ORM lookup on a missing field | no | yes | no |

`unknown-*`, `implicit-any-*`, `not-required-key-access` and `unreachable-except-clause` are errors only on the API scope. Outside it they stay at pyrefly's defaults, and a warning does not fail `pyrefly check`. That is the scope [DECISIONS.md#tooling](DECISIONS.md#tooling) kept when the third checker was pyright. The pyrefly column, and the ty and mypy columns of the rows that third checker used to own, come from hand mutants run against ty 1.5.0, pyrefly 1.5.3 and mypy 2.4.1. Subclassing an allauth class does not produce `Unknown`: pyrefly reads the library source, and `core/api/auth.py` is clean with those rules on.

## Overrides

Every overriding method carries `typing.override` (`@override` above other decorators, below `@property`). A hook renamed upstream then fails the checkers instead of never running.

## Deprecated APIs

A call to a [PEP 702](https://peps.python.org/pep-0702/) `@deprecated` API fails the checkers. Replace it; never suppress.

## Suppressions

- Fix the type first: `isinstance`, an annotation, a declared reverse accessor, `cast()` for a library returning `Any`.
- If a suppression is unavoidable, it names its rule (`# ty: ignore[rule]`, `# type: ignore[code]`, `# pyrefly: ignore[rule]`; mypy's first when a line needs several); blanket and unused ones fail ruff and the checkers.
- pyrefly's `enabled-ignores` is `pyrefly` only, so a `# type: ignore` does not hide a pyrefly error. `unused-ignore` fails an unused `# pyrefly: ignore`. pyrefly 1.5 has no `ignore-without-code`, so a blanket `# pyrefly: ignore` still suppresses the line; `scripts/checks/type_checker_scopes.py` rejects one that does not name a rule.
- `ANN401` refuses `Any` parameters and returns: use `object`, a `ParamSpec`, or `TypedDict` + `Unpack`.
- `scripts/checks/suppressions.py` counts every `noqa`, type-checker ignore, linter directive, skipped or deselected test, per-file-ignores rule, file exclusion and explicit production `Any` against [suppressions-allowed.txt](../scripts/checks/suppressions-allowed.txt). A count may only go down, and an entry that is no longer needed fails too.

### Permanent

| Workaround | Where | Why |
| --- | --- | --- |
| `# pyrefly: ignore[bad-override]` | `apps/users/models.py` `User.is_active` | ty needs the field annotation; pyrefly reports `bad-override` against `AbstractBaseUser.is_active` |
| `F403` | `config/settings/{local,production,test}.py` | Django reads settings as module globals |
| `S104` | `config/settings/local.py` | A Host header value, not a bind |
| `N801` | `core/api/auth.py` `cookieAuth` | Ninja names the OpenAPI scheme after the class |
| `INP001`, `S108` | `docker/prod/gunicorn.conf.py` | Read by path; heartbeat file on `/dev/shm` |
| `S101`, `S105`, `S106`, `S603` | tests | pytest asserts, fake credentials |
| `COM812` | `lint.ignore` | [Conflicts with the formatter](https://docs.astral.sh/ruff/formatter/#conflicting-lint-rules) |
| `ARG001`–`ARG003` | files listed in `pyproject.toml` | The framework passes the argument by name (error handlers, password validators, pytest fixtures, Ninja `request`) |
| `*/migrations/*.py` | `extend-exclude` | Generated; django-migration-linter checks them |

## Strict API

- pyrefly sub-configs cover `apps/*/api/**`, `core/api/**` and `core/sentry.py`, the same files as `[[tool.ty.overrides]]`. `scripts/checks/type_checker_scopes.py` fails when a glob matches nothing, a `core/api` module is outside that set, the two sets differ, or a `# pyrefly:` comment sits in a file pyrefly excludes (migrations, dotfiles, virtualenvs).
- pyrefly 1.5 takes one glob per sub-config, not a list. The three strict sub-configs set the same errors.
- Those errors are `unknown-variable-type`, `unknown-argument-type`, `unknown-attribute-type`, `implicit-any-lambda`, `partially-unknown-type`, `unknown-from-error`, `implicit-any-type-argument`, `untyped-function-decorator`, `untyped-class-decorator`, `not-required-key-access` and `unreachable-except-clause`. They report `Unknown` and implicit `Any`, not explicit `Any`. ty adds `unsound-return` and `missing-type-argument` on the same paths (`[[tool.ty.overrides]]`), not on the domain, where `objects` is `Manager[Unknown]` to ty.
- `core/api/auth.py` is in that set. Pyright kept it in standard mode because allauth ships no stubs (`reportMissingTypeStubs`). Pyrefly reads the library source, and the strict rules are clean on that module.
- `isinstance(value, list | tuple)` is `implicit-any-type-argument` (the union is a type expression). `isinstance(value, (list, tuple))` is the same runtime check.
- A Pydantic validator's raw input is `Any`: annotate `object` and narrow with a `TypeIs` guard, not `cast()` (`_is_mapping` in `core/api/schemas.py`).
- Read a Ninja context as `dict[str, object] | None` and narrow (`UserOut.resolve_url`).
- Ninja types `OpenAPISchema` and `Parser.parse_body` as unparameterised dicts (`DictStrAny`). Cast those returns to `dict[str, object]` at the Ninja boundary (`core/api/negotiation.py`, `core/api/parsers.py`).

## Model field annotations

Every model field carries its django-stubs generic type; without it ty sees `Unknown`. `scripts/checks/field_annotations.py` enforces it.

```python
name: CharField[str | int | Combinable, str] = CharField(max_length=255)
owner: ForeignKey[User | Combinable, User] = ForeignKey(User, on_delete=PROTECT)
```

Nullable: add `| None` to both arguments.

`User.is_active` repeats `BooleanField[bool | Combinable, bool]` so ty accepts `user.is_active = False`. The union django-stubs gives `AbstractBaseUser.is_active` (`bool | BooleanField[bool, bool]`) makes that assignment fail ty 1.5, and the field annotation makes pyrefly report `bad-override`. The line carries `# pyrefly: ignore[bad-override]` ([permanent](#permanent), [upstream](#upstream-workarounds)).

## Upstream workarounds

Review on every django-stubs, Django Ninja, ty or pyrefly upgrade. django-stubs 6.1.3 does not ship [#3763](https://github.com/typeddjango/django-stubs/pull/3763), so the field annotations stay.

### Tracked upstream

| Workaround | Remove when |
| --- | --- |
| Field annotations and their check | django-stubs ships [#3763](https://github.com/typeddjango/django-stubs/pull/3763) |
| `# pyrefly: ignore[bad-override]` on `User.is_active` (`apps/users/models.py`) | one annotation satisfies ty, pyrefly and mypy |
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
