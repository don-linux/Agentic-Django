# Typing

Two checkers run in `scripts/check.sh lint` ([DECISIONS.md#tooling](DECISIONS.md#tooling)). On the host: `uv run ty check` and `uv run --env-file .env mypy .`.

- **ty** (`[tool.ty]`): whole repository. Reads only `# ty: ignore[rule]`. On `apps/*/api/`, `core/api/` and `core/sentry.py` it also refuses `unsound-return` and `missing-type-argument`. ([ty: Django](https://docs.astral.sh/ty/features/third-party/django/))
- **mypy** with the django-stubs plugin (`[tool.mypy]`): whole repository, and the rest of `--strict` on the domain layer ([ARCHITECTURE.md#strict-typing](ARCHITECTURE.md#strict-typing)). The only one that knows settings, ORM lookups and `pk`.
- **ruff** `ANN` rules catch a missing annotation before either runs.

## What each one catches

| Mistake | ty | mypy + plugin |
| --- | --- | --- |
| Wrong attribute, `None` not checked, wrong return type | yes | yes |
| Method on a model field (`obj.public_id.upper()`) | with the [field annotation](#model-field-annotations) | yes |
| `Any` returned where a type is promised | API layer | domain layer |
| Frozen Pydantic field assigned | yes | no |
| Unknown setting, ORM lookup on a missing field | no | yes |

## Overrides

Every overriding method carries `typing.override` (`@override` above other decorators, below `@property`). A hook renamed upstream then fails the checkers instead of never running.

## Deprecated APIs

A call to a [PEP 702](https://peps.python.org/pep-0702/) `@deprecated` API fails both checkers. Replace it; never suppress.

## Suppressions

- Fix the type first: `isinstance`, an annotation, a declared reverse accessor, `cast()` for a library returning `Any`.
- If a suppression is unavoidable, it names its rule (`# ty: ignore[rule]`, `# type: ignore[code]`); blanket and unused ones fail ruff, ty and mypy.
- `ANN401` refuses `Any` parameters and returns: use `object`, a `ParamSpec`, or `TypedDict` + `Unpack`.

### Suppressions that stay

| Suppression | Where | Why |
| --- | --- | --- |
| `F403` | `config/settings/{local,production,test}.py` | Django reads settings as module globals |
| `S104` | `config/settings/local.py` | A Host header value, not a bind |
| `N801` | `core/api/auth.py` `cookieAuth` | Ninja names the OpenAPI scheme after the class |
| `INP001`, `S108` | `docker/prod/gunicorn.conf.py` | Read by path; heartbeat file on `/dev/shm` |
| `S101`, `S105`, `S106`, `S603` | tests | pytest asserts, fake credentials |
| `COM812` | `lint.ignore` | [Conflicts with the formatter](https://docs.astral.sh/ruff/formatter/#conflicting-lint-rules) |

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
