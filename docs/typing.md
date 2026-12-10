# Typing

Three checkers, each for what only it checks ([ADR 0021](decisions/0021-three-type-checkers-each-for-what-only-it-checks.md)). All are pinned in the `dev` group and run in `scripts/check.sh lint` ([development.md#checks](development.md#checks), [ci.md#lint](ci.md#lint)).

- **ty** (`[tool.ty]`): whole repository, first. Reads only `# ty: ignore[rule]`. Finds the environment through `VIRTUAL_ENV` ([with-docker.md#running-as-root](development/with-docker.md#running-as-root)). Reads django-stubs without a plugin, so it sees a model field only through its annotation ([below](#model-field-annotations)). Editor language server: the Dev Container's `astral-sh.ty` runs the pinned ty in `/opt/venv` (`ty.importStrategy`).
- **mypy** (`[tool.mypy]`) with the django-stubs plugin: whole repository; the only checker that knows settings, the ORM and `pk`. `disallow_untyped_defs` everywhere; the rest of `--strict` on services, selectors, models, managers, `core.{exceptions,errors,tasks,sentry}` and `core.models` once added ([ARCHITECTURE.md#strict-typing](ARCHITECTURE.md#strict-typing)).
- **pyright** (`[tool.pyright]`, installed as `pyright[nodejs]` so Node.js comes from `uv.lock`): only `apps/**/api`, `core/api` and `core/sentry.py`, in `strict` mode ([below](#strict-api)). Write `apps/**/api`: pyright's `include` silently matches no directory through a single `*` (`scripts/checks/type_checker_scopes.py` refuses one).
- ruff's `ANN` rules catch a missing annotation in pre-commit, before any checker.

On the host: `uv run --env-file .env scripts/check.sh lint`, or one checker with `uv run ty check`, `uv run --env-file .env mypy .` (it imports the settings), `uv run pyright`.

## What each one catches

| Mistake | ruff | ty | mypy + plugin | pyright (API only) | tests |
| --- | --- | --- | --- | --- | --- |
| Public function without annotations | yes (`ANN`) | no | yes | yes | yes |
| Wrong attribute on a schema, field or service argument | no | yes | yes | yes | yes |
| `.values()` where `QuerySet[Model]` is declared | no | yes | yes | yes | yes |
| `.first().name` without a `None` check | no | yes | yes | yes | yes |
| Wrong method on a model field (`obj.public_id.upper()`) | no | with the field annotation | yes | with the field annotation | yes |
| Possibly unbound variable | no | no (rule off: false positives) | yes (`possibly-undefined`) | yes | no |
| `Unknown` value in an endpoint or schema | no | no | no | yes | no |
| `Any` returned where a type is promised | no | API only (`unsound-return`) | domain only (`warn_return_any`) | no | no |
| Assignment to a frozen Pydantic field | no | yes | no | no | when run |
| `@override` method that no longer overrides anything | no | yes | yes | yes | when called |
| Call to a `@deprecated` API | some (`DTZ`, `UP`) | yes | yes | yes | when run |
| Unknown setting (`settings.TRUSTED_PROXY_CONT`) | no | no | yes | no | yes |
| ORM lookup on a missing field | no | no | yes | no | yes |
| `user.pk` used as non-`int` | no | no | yes | no | yes |
| Status code missing from `response=` | no | no | no | no | yes |

## Strict API

- pyright `strict` on `apps/*/api/`, `core/api/` (listed module by module), `core/sentry.py`; `type_checker_scopes.py` fails when a module is missing. New app API code under `apps/<app>/api/` is covered automatically.
- Strict reports `Unknown` (e.g. a `dict` from `Any`, a generic without type arguments), not explicit `Any`. On the same paths ty adds `unsound-return` and `missing-type-argument` (`[[tool.ty.overrides]]`). Not on the domain: ty sees `objects` as `Manager[Unknown]`.
- A Pydantic validator's raw input is `Any`: annotate `object` and narrow with a `TypeIs` guard, not `cast()` (`_is_mapping` in `core/api/schemas.py`; `_is_dict`/`_is_sequence` in `core/sentry.py`).
- `core.sentry` hooks are generic (`scrub_event[E](event: E, hint: Hint) -> E`, same for `scrub_span`): `sentry_sdk.init` binds `E` to `Event`/`SpanJSON`; tests pass plain values without `cast()`.
- Read a Ninja context as `dict[str, object] | None` and narrow (`UserOut.resolve_url` in `apps/users/api/views.py`).
- `get_openapi_schema()` returns a bare `dict`: read it through a function with a declared return (`_openapi_schema` in `core.api.negotiation`).
- `core/api/auth.py` stays in `standard` mode ([Permanent](#permanent)).

## Overrides

- Every method or attribute that overrides a base class's carries `typing.override` (ty `missing-override-decorator`, mypy `explicit-override`, pyright `reportImplicitOverride`). A hook renamed upstream then fails the checkers instead of silently never running.
- `@override` goes above other decorators, but below `@property`.
- ruff skips `FBT001` on an `@override` method: the signature belongs to the base.

## Deprecated APIs

- A call to a [PEP 702](https://peps.python.org/pep-0702/) `@deprecated` API fails all three checkers (ty `deprecated`, mypy `deprecated`, pyright `reportDeprecated`). Replace it with what the message names; never suppress.
- pyright also flags deprecated overloads mypy misses, e.g. `@contextmanager` on `-> Iterator[T]` (use `-> Generator[T]`).

## Suppressions

- Each checker reads only its own rule-scoped comment and fails on an unused one: `# ty: ignore[rule]`, `# type: ignore[code]` (mypy), `# pyright: ignore[rule]` (only in pyright's scope; `type_checker_scopes.py` refuses one elsewhere).
- Several checkers on one line: one comment each, mypy's first (mypy reads `# type: ignore` only at the start; `[code, ty:rule]` does not work).
- Try a real type first: `isinstance`, annotate the variable, declare the reverse accessor (`emailaddress_set: RelatedManager[EmailAddress]` from `django_stubs_ext.db.models.manager`), `cast()` for a library returning `Any`. In tests, build the real object (unsaved instance, hand-built `UploadedFile`), not `None` or `SimpleNamespace`.
- `ANN401` refuses `Any` parameters and returns, tests included: use `object`, a `ParamSpec`, or `TypedDict` + `Unpack`. A `django.test.Client` response is `core.tests.responses.ClientResponse` (django-stubs keeps the class private).

### Suppressions that stay

`scripts/checks/suppressions.py` ratchets every suppression (rules: its docstring) against `scripts/checks/suppressions-allowed.txt`; counts only go down.

| Suppression | Where | Why |
| --- | --- | --- |
| `F403` (`from .base import *`) | `config/settings/{local,production,test}.py` | Django reads settings as one module's globals; naming each would duplicate `base.py`. |
| `S104` (`"0.0.0.0"`) | `config/settings/local.py` `ALLOWED_HOSTS` | A Host header, not a bind: `runserver 0.0.0.0:8000` prints that URL and a browser sends it. |
| `S105` (`DEFAULT_PASSWORD`) | `seed_dev.py` | Documented dev password; the command refuses non-DEBUG unless given `--allow-non-debug` and its own `--password`. |
| `N801` (`class cookieAuth`) | `core/api/auth.py` | [Permanent](#permanent). |
| `INP001` | `docker/prod/gunicorn.conf.py` | Read by path, not a package; both fixes would make `docker/prod` a package, and moving it into `config` would bust the image's `collectstatic` layer. |
| `S108` (`/dev/shm`) | `gunicorn.conf.py` `worker_tmp_dir` | [gunicorn FAQ](https://gunicorn.org/faq/#how-do-i-avoid-blocking-in-osfchmod): heartbeat on a disk-backed `/tmp` can block; the image may run without the compose tmpfs. Made with `mkstemp`. |
| `S101`, `S105`, `S106`, `S603` | `**/tests/**`, `S101` in `conftest.py` | pytest asserts, made-up credentials, fixed argv. |
| `*/migrations/*.py` | `extend-exclude` | Generated; `django-migration-linter` checks them. |
| `COM812` | `lint.ignore` | [Conflicts with the formatter](https://docs.astral.sh/ruff/formatter/#conflicting-lint-rules). |
| `ARG001`–`ARG003` | files listed in `pyproject.toml` | Framework passes the argument by name (error handlers, password validators, pytest fixtures, Ninja `request`). A positional-only one gets a leading underscore instead. |

### `Any` that stays

Counted per file by the same ratchet (`typing.Any:<file>`). Every other `Any` in production code comes from a dependency's types (django-stubs, allauth without `py.typed`, Ninja/Pydantic, typeshed, celery, sentry-sdk) and is narrowed or passed on.

| `Any` | Where | Why |
| --- | --- | --- |
| `dict[str, Any]` return of `parse_body` | `core/api/parsers.py` | Ninja's `Parser.parse_body` returns `DictStrAny`; an override may not narrow it, and the three checkers accept nothing narrower. |
| `dict[str, Any]` of `_openapi_schema` | `core/api/negotiation.py` | Ninja's `OpenAPISchema`; a `Protocol`/`TypedDict` is rejected by ty (`unsound-return`) and pyright strict. |

## Model field annotations

Every model field carries its django-stubs generic type; without it ty and pyright see `Unknown`:

```python
name: CharField[str | int | Combinable, str] = CharField(max_length=255)
owner: ForeignKey[User | Combinable, User] = ForeignKey(User, on_delete=PROTECT)
```

- Arguments are the set and get types (`_pyi_private_set_type`/`_pyi_private_get_type`). Nullable: add `| None` to both; mypy's plugin fails when annotation and `null=` disagree.
- A field redeclaring a base attribute takes its own field type: `User.is_active` is `BooleanField[bool | Combinable, bool]` (ty refuses assignment through django-stubs' union on `AbstractBaseUser.is_active`).
- `scripts/checks/field_annotations.py` enforces it. No runtime or `makemigrations` effect.
- Temporary: [Tracked upstream](#tracked-upstream).

## Upstream workarounds

Review this section on every django-stubs, Django Ninja, ty or pyright upgrade ([maintain-django-template](../.agents/skills/maintain-django-template/SKILL.md), step 6).

### Tracked upstream

A fix counts only once it is in a release the template pins.

| Workaround | Where | Remove when | Then |
| --- | --- | --- | --- |
| Explicit generic annotation on every model field + `scripts/checks/field_annotations.py` | `apps/*/models.py` | A django-stubs release ships [typeddjango/django-stubs#3763](https://github.com/typeddjango/django-stubs/pull/3763) (PEP 696 defaults on fields) | Bump django-stubs and -ext; in a scratch copy drop one annotation and confirm `reveal_type(user.public_id)` is `UUID` in all three checkers; then delete the annotations, the check, [Model field annotations](#model-field-annotations) and the AGENTS.md rule. |
| `cookieAuth` overrides `__call__`, not `authenticate`, so a write without a staff session is 401, not a CSRF 403 | `core/api/auth.py` | A django-ninja release fixes [vitalik/django-ninja#1464](https://github.com/vitalik/django-ninja/issues/1464) | Override `authenticate` as the [guide](https://django-ninja.dev/guide/authentication/#multiple-authenticators) shows; keep `core/tests/http/test_csrf_and_credentials.py` passing. |
| `UserUpdateIn.name: str \| None` with `WithJsonSchema` + `reject_null` (optional, not nullable) | `apps/users/api/views.py` | A django-ninja release fixes [vitalik/django-ninja#1655](https://github.com/vitalik/django-ninja/issues/1655) (`MISSING` defaults in JSON schema) | `name: str \| MISSING = Field(default=MISSING, max_length=255)`; delete both helpers; keep `apps/users/tests/http/test_views.py` passing. |
| Per-request throttle copies in a `ContextVar` (`PerRequestStateMixin`) | `core/api/throttling.py` | A django-ninja release ships [vitalik/django-ninja#1857](https://github.com/vitalik/django-ninja/pull/1857) (per-request throttle state) | Delete the mixin and `core/tests/ninja/test_throttle_state.py`. |

### Permanent

| Workaround | Where | Reason |
| --- | --- | --- |
| `core/api/auth.py` in pyright `standard` mode | `[tool.pyright]` `strict` omits it | django-allauth ships no types (`reportMissingTypeStubs`); a local stub would duplicate allauth's API. |
| `# noqa: N801` on `class cookieAuth` | `core/api/auth.py` | Ninja names the OpenAPI security scheme after the class `__name__`; the contract publishes `cookieAuth`. |

### Django Ninja mechanisms

Where the template departs from the Ninja guide, or relies on undocumented Ninja behaviour. Recheck the "pinned by" tests on every Ninja upgrade (it is pinned with `==`, so an upgrade is always a pull request).

| Mechanism | Guide | What the template does | Pinned by |
| --- | --- | --- | --- |
| Session auth + CSRF | [Multiple authenticators](https://django-ninja.dev/guide/authentication/#multiple-authenticators), [CSRF](https://django-ninja.dev/guide/csrf/#session-django_auth-authentication) | `API_AUTH` tries `X-Session-Token` first, so a token request never reaches Ninja's CSRF check; `cookieAuth` returns no user without a staff session ([Tracked upstream](#tracked-upstream)). | `core/tests/http/test_csrf_and_credentials.py` |
| `HEAD`, `OPTIONS`, `405` | [Multiple methods](https://django-ninja.dev/guide/operations/#handling-multiple-methods) | `ApiContractMiddleware` answers them for every route: no duplicate `operationId`s ([api.md](api.md#head-options-and-405)). | — |
| Throttles | [Custom throttles](https://django-ninja.dev/guide/throttling/#custom-throttles) | Ninja keeps one throttle instance per process; `core.api.throttling` checks each request on a `ContextVar` copy. Relies on Ninja calling `wait()` right after `allow_request()` in the same thread/task (`ninja/operation.py`). | `core/tests/ninja/test_throttle_state.py` |
| Schema and Swagger views | [Protecting the docs](https://django-ninja.dev/guide/openapi/#protecting-the-docs) | `docs_decorator=staff_docs_required` (`core/api/auth.py`): JSON 401/403 instead of an admin-login redirect; accepts `X-Session-Token`. | — |
| Parser errors | [Request parsers](https://django-ninja.dev/guide/parsers/) | Ninja wraps any parser error as `HttpError(400)` (`parse_error`); `core.api.exceptions` reads `__cause__` only to keep the parser's 415. | `core/tests/ninja/test_parsers.py` |
| `HttpError` codes | [Handling errors](https://django-ninja.dev/guide/errors/) | `core.api.exceptions` maps a plain `HttpError` to its status's registered code (409 keeps `error`). On upgrade, grep Ninja for `HttpError(` and give a new raise site its code. | `core/tests/ninja/test_http_error_codes.py` |
| Validation `loc` | [Handling errors](https://django-ninja.dev/guide/errors/) | Drops Ninja's source/param prefix so `fields` uses the schema's field names. | `core/tests/ninja/test_validation_shape.py` |
| Schema and docs URL names | [OpenAPI docs](https://django-ninja.dev/guide/openapi/) | `core.api.negotiation` recognises `openapi-json` and `openapi-view` by URL name. | `core/tests/ninja/test_not_acceptable.py` |
| Test client | [Testing: JSON body](https://django-ninja.dev/guide/testing/#json-body) | `TestClient` needs `content_type="application/json"` with `json=`, because `core.api.parsers` checks it (only `tests/ninja/`). | — |
