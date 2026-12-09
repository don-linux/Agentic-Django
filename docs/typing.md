# Typing

Three type checkers run on every change, each for what only it checks ([ADR 0021](decisions/0021-three-type-checkers-each-for-what-only-it-checks.md)). ty runs first, on the whole repository, in a fraction of a second. mypy runs with the django-stubs plugin, the only one that knows the app registry, the ORM and the settings. pyright checks the API layer and the Sentry hooks in `strict` mode, where no type may be `Unknown`. All three are pinned in the `dev` group of `pyproject.toml` and run in `scripts/check.sh lint` ([development.md#checks](development.md#checks)), in the container and in CI ([ci.md#lint](ci.md#lint)).

## Running them

Inside the dev container, run `scripts/check.sh lint`. On the host, or from CI, use the project environment through uv:

```bash
uv run --env-file .env scripts/check.sh lint               # every check below, as CI runs it
uv run ty check                                            # ty alone, on the whole repository
uv run --env-file .env mypy .                              # mypy with the django-stubs plugin (it imports the settings)
uv run pyright                                             # pyright alone, on the API layer and the Sentry hooks
```

- `ty` reads `[tool.ty]`: Python 3.14, the rules below at `error`, and only its own suppressions. It finds the project environment through `VIRTUAL_ENV`, which `uv run` sets and the dev image names ([with-docker.md#running-as-root](development/with-docker.md#running-as-root)). It writes no cache. It reads django-stubs as plain stubs, without a plugin, so it sees a model field through its annotation ([below](#model-field-annotations)). It is also the editor's language server: the Dev Container installs the `astral-sh.ty` extension, which runs the ty pinned in `/opt/venv` (`ty.importStrategy`, `core/tests/test_compose.py`). The mypy extension runs beside it; pyright's strict check shows only in `scripts/check.sh lint` and CI.
- `pyright` is installed as `pyright[nodejs]`. The `nodejs` extra pulls `nodejs-wheel-binaries`, pinned in `uv.lock`, and pyright-python uses it before anything else, so Node.js is never downloaded at run time. `[tool.pyright]` in `pyproject.toml` includes `apps/**/api`, `core/api` and `core/sentry.py` only, and checks them in `strict` mode ([below](#strict-api)), except `core/api/auth.py`, in `standard` mode. Write `apps/**/api`, not `apps/*/api`: in `include`, pyright matches no directory through a single `*`, and says nothing (`scripts/checks/type_checker_scopes.py` refuses one).
- `mypy` reads `[tool.mypy]`. Every module needs annotations (`disallow_untyped_defs`), and `enable_error_code` adds `possibly-undefined`, `truthy-bool`, `ignore-without-code`, `exhaustive-match`, `unimported-reveal`, `explicit-override` ([Overrides](#overrides)) and `deprecated` ([Deprecated APIs](#deprecated-apis)). The domain layer also gets the rest of `--strict`: services, selectors, models and managers, `core.exceptions`, `core.errors` and `core.tasks`, and `core.models` once a project adds it ([cookbook/base-model.md](cookbook/base-model.md)) ([ARCHITECTURE.md#strict-typing](ARCHITECTURE.md#strict-typing)), and so do the Sentry hooks in `core.sentry`.
- ruff's `ANN` rules fail on a public function without annotations, also in pre-commit, before any checker runs.

## What each one catches

What each tool reports for a typical mistake. pyright reports it only in the API layer and the Sentry hooks:

| Mistake | ruff | ty | mypy + plugin | pyright | tests |
| --- | --- | --- | --- | --- | --- |
| A view or public function without annotations | yes (`ANN`) | no | yes | yes ([strict](#strict-api)) | yes |
| A wrong attribute on a schema, a model field or a service argument | no | yes | yes | yes | yes |
| A selector that returns `.values()` where a `QuerySet[Model]` is declared | no | yes | yes | yes | yes |
| `.first().name` without a `None` check | no | yes | yes | yes | yes |
| A method of the wrong type on a model field (`obj.public_id.upper()`) | no | yes, with the field annotation ([below](#model-field-annotations)) | yes | yes, with the field annotation | yes |
| A variable that may be unbound | no | no (`possibly-unresolved-reference` is off: it reports false positives) | yes (`possibly-undefined`) | yes | no |
| A value of unknown type in an endpoint or schema, such as a `dict` built from `Any` | no | no | no | yes, in `apps/*/api/` and `core/api/` ([strict](#strict-api)) | no |
| An `Any` returned where an endpoint or a schema promises a type | no | yes (`unsound-return`, [strict](#strict-api)) | no; in the domain, yes (`warn_return_any`) | no | no |
| An assignment to a field of a frozen Pydantic model (`ConfigDict(frozen=True)`, `Field(frozen=True)`) | no | yes | no | no | when a test runs it |
| A hook that a dependency upgrade renamed or removed, so the method overrides nothing | no | yes ([`@override`](#overrides)) | yes | yes | only if a test calls it |
| A call to an API its library marks `@deprecated`, such as `datetime.utcnow()` | some (`DTZ`, `UP`) | yes ([`deprecated`](#deprecated-apis)) | yes | yes | when a test runs it (warnings are errors) |
| A setting that does not exist (`settings.TRUSTED_PROXY_CONT`) | no | no | yes (plugin) | no | yes |
| An ORM lookup on a field that does not exist (`filter(nmae=...)`) | no | no | yes (plugin) | no | yes |
| `user.pk` used as something other than an `int` | no | no (`Unknown`) | yes | no (`Any`) | yes |
| An operation that returns a status code missing from its `response=` map | no | no | no | no | yes |

Only mypy with the plugin sees the settings and the ORM. Only pyright refuses an `Unknown` type. Only the tests see what Ninja does at run time.

## Strict API

pyright checks `apps/*/api/`, `core/api/` and `core/sentry.py` in `strict` mode (`strict` in `[tool.pyright]`, which lists `core/api/` module by module; `scripts/checks/type_checker_scopes.py` fails when a module is missing). Every endpoint and schema an app adds lives under `apps/<app>/api/`, so new API code gets it without any change. In strict mode an `Unknown` type is an error: a value whose type pyright cannot work out, such as a `dict` taken from an `Any`, or a generic class used without its type arguments.

Strict mode reports `Unknown`, not an explicit `Any`. On the same paths ty adds `unsound-return`, an `Any` returned where the signature promises a type, and `missing-type-argument` (`[[tool.ty.overrides]]`; `scripts/checks/type_checker_scopes.py` fails when a glob matches no file or a strict module falls outside it). Neither rule runs on the domain: ty sees a model's `objects` as `Manager[Unknown]`, and there mypy's `warn_return_any` with the plugin already checks what a function returns.

The raw input of a Pydantic validator is `Any`, so annotate it as `object` and narrow it before you use it:

- Narrow with a `TypeIs` guard instead of a `cast()`: `_is_mapping` in `core/api/schemas.py`, and `_is_dict` and `_is_sequence` in `core/sentry.py`, which walks the JSON sentry-sdk passes its hooks the same way. The hooks are generic, `scrub_event[E](event: E, hint: Hint) -> E` and the same for `scrub_span`: they filter the object they get in place and return it, whatever its shape, and `sentry_sdk.init` checks them as `before_send` and `before_send_span` with `E` bound to sentry-sdk's `Event` and `SpanJSON`. A test passes a plain dict, a list or `None` without a `cast()`.
- Read a context as `object` and narrow it: `UserOut.resolve_url` in `apps/users/api/views.py` takes `context: dict[str, object] | None` and checks `isinstance(request, HttpRequest)`.
- Django Ninja's `get_openapi_schema()` returns a `dict` with no type arguments, so read it through a function with a declared return type, as `core.api.negotiation` does: `def _openapi_schema() -> dict[str, Any]`.

One module of `core/api/` stays in pyright's `standard` mode, with its row in [Permanent](#permanent): `auth.py` imports django-allauth, which ships no types (`reportMissingTypeStubs`). It has no fix in this repository that is not a local stub or a suppression. ty's rules above cover it.

## Overrides

Every method that overrides a method or attribute of a base class says so with `@override`, from `typing`: model `save` and `clean`, admin and allauth adapter hooks, the cache backend, throttles, paginators, parsers, middleware and management commands. All three checkers enforce it: ty with `missing-override-decorator`, mypy with the `explicit-override` error code, pyright with `reportImplicitOverride`.

When a dependency upgrade renames or removes a hook the template overrides, the method keeps its `@override` but no longer overrides anything. The checkers then fail ("marked as override, but no base method"; ty's `invalid-explicit-override`), where before the method would silently never be called.

- Put `@override` above the method's other decorators. With `@property`, put it below `@property`: `override` takes a function, not a `property`.
- ruff does not ask for keyword-only booleans (`FBT001`) in a method marked `@override`: its signature belongs to the base class.

## Deprecated APIs

A call to a function, class or overload that its library marks `@deprecated` ([PEP 702](https://peps.python.org/pep-0702/)) fails all three checkers: ty through `deprecated`, mypy through the `deprecated` error code, pyright through `reportDeprecated`. typeshed and django-stubs mark deprecations this way, so a deprecated call shows up before any test runs it. The tests catch the same calls only when they execute them (warnings are errors).

- pyright also reports a deprecated overload that mypy does not. One example: `@contextmanager` on a function annotated `-> Iterator[T]`, which should be `-> Generator[T]`.
- Replace the call with what the deprecation message names. Do not suppress it.

## Suppressions

Each checker has its own suppression comment, scoped to one rule, and fails on one that is no longer needed:

- ty reads only `# ty: ignore[rule]` (`respect-type-ignore-comments = false`), refuses one without a rule (`blanket-ignore-comment`) and reports an unused one (`unused-ignore-comment`).
- mypy reads only `# type: ignore[code]`, and fails on an unused one (`warn_unused_ignores`).
- pyright reads only `# pyright: ignore[rule]` (`enableTypeIgnoreComments = false`) and fails on an unused one (`reportUnnecessaryTypeIgnoreComment`), in the files it checks. Anywhere else it would never be read, so `scripts/checks/type_checker_scopes.py` refuses a `# pyright:` comment outside them.
- A line that several checkers flag carries one comment for each, mypy's first: mypy reads `# type: ignore` only at the start of the comment. `# type: ignore[code, ty:rule]` does not work, because mypy reports the `ty:` code as unused.

Before you add a comment, try a real type:

- narrow with `isinstance`;
- annotate the variable;
- declare the reverse accessor (`emailaddress_set: RelatedManager[EmailAddress]`, from `django_stubs_ext.db.models.manager`);
- use `cast()` for a library that returns `Any`.
- in a test, build the real object instead of passing `None` or a `SimpleNamespace`: an unsaved model instance, a `FileField` on no model, a hand-built `UploadedFile`. A parsed JSON body is `dict[str, Any]`, and an attribute a logging filter adds is read through a `logging.Formatter`.

A suppression that stays is listed in [Upstream workarounds](#upstream-workarounds).

Ruff's `ANN401` refuses a parameter or a return typed `Any` outside the tests: use `object`, a `ParamSpec` for a decorator, or a `TypedDict` with `Unpack` for keyword arguments passed through. A method marked `@override` keeps the signature its base class gives it.

### Suppressions that stay

`scripts/checks/suppressions.py` counts every `noqa`, type-checker ignore, ShellCheck, hadolint or zizmor directive (in shell scripts, workflows and Dockerfiles), skip and xfail, every rule a `[tool.ruff.lint.per-file-ignores]` glob turns off, every rule `lint.ignore` turns off everywhere, and every pattern that keeps files from ruff (`extend-exclude`) or from a pre-commit hook (`exclude:`), against `scripts/checks/suppressions-allowed.txt`: a count may only go down. A per-file-ignores rule that hides no violation in the files its glob covers fails too: ruff reports an unused `noqa` (RUF100), not an unused per-file-ignores entry. Each one that stays, and why:

| Suppression | Where | Why it stays |
| --- | --- | --- |
| `F403` on `from .base import *` | `config/settings/{local,production,test}.py` | Django reads settings as the upper-case globals of one module ([Django settings](https://docs.djangoproject.com/en/6.1/topics/settings/#designating-the-settings)): an environment module re-exports every base setting and overrides some. Naming each one would repeat the whole of `base.py` and drift from it; [F403](https://docs.astral.sh/ruff/rules/undefined-local-with-import-star/) has no other fix. |
| `S104` on `"0.0.0.0"` | `config/settings/local.py` (`ALLOWED_HOSTS`) | A Host header, not a bind address: `runserver 0.0.0.0:8000` in the dev container prints `http://0.0.0.0:8000/` (Django 6.1 `runserver.py`), and a browser that opens it sends that Host. [S104](https://docs.astral.sh/ruff/rules/hardcoded-bind-all-interfaces/) flags the string wherever it appears. |
| `S105` on `DEFAULT_PASSWORD` | `apps/users/management/commands/seed_dev.py` | The documented password of the development seed users; the command refuses to run outside DEBUG unless given `--allow-non-debug`. [S105](https://docs.astral.sh/ruff/rules/hardcoded-password-string/) flags any string assigned to a name with `password` in it. |
| `TRY400` on `logger.error` | `apps/users/adapters.py` (`send_mail`) | `logger.exception` would log the traceback of `SMTPRecipientsRefused`, which holds the address ([email.md](email.md#how-it-works)); `test_an_smtp_failure_log_leaves_out_the_recipient` pins it. [TRY400](https://docs.astral.sh/ruff/rules/error-instead-of-exception/) accepts an `error` call in a handler only with `exc_info=True` or `exc_info=sys.exc_info()` (ruff 0.17.6 `ruff_python_semantic/src/analyze/logging.rs`, `exc_info`), which is the traceback again; `exc_info=False` still fails it. |
| `N801` on `class cookieAuth` | `core/api/auth.py` | [Permanent](#permanent): Ninja names the security scheme after the class, with no attribute to set it. |
| `INP001` | `docker/prod/gunicorn.conf.py` | gunicorn reads the file by path (`-c docker/prod/gunicorn.conf.py`); it is no module of a package. [INP001](https://docs.astral.sh/ruff/rules/implicit-namespace-package/)'s two fixes, an `__init__.py` or `namespace-packages`, would both declare `docker/prod` a package, and moving the file into the `config` package would make it an input of the image's `collectstatic` layer (`docker/prod/Dockerfile` copies `docker/prod/` after it). `docker/prod/healthcheck.py` is a standalone script and says so with a [PEP 723](https://peps.python.org/pep-0723/) block, which INP001 skips. |
| `S108` on `/dev/shm` | `docker/prod/gunicorn.conf.py` (`worker_tmp_dir`) | gunicorn's documented setting for containers, where `/tmp` may be on disk: the heartbeat `os.fchmod` can block a worker on a disk-backed directory (gunicorn 27.0.1 `worker_tmp_dir`, and the [FAQ](https://gunicorn.org/faq/#how-do-i-avoid-blocking-in-osfchmod)). `docker/prod/compose.yaml` mounts `/tmp` as a tmpfs, but the image also runs without that compose file, and every container has `/dev/shm`. The file is made with `mkstemp`, so [S108](https://docs.astral.sh/ruff/rules/hardcoded-temp-file/)'s guessable name does not apply. |
| `S101`, `ANN`, `S105`, `S106`, `S603` | `**/tests/**`; `S101` also in `conftest.py` | pytest asserts; credentials made up for a test; fixed argv for the tests that need a new interpreter or compose. |
| `*/migrations/*.py` | `extend-exclude` | Generated by `makemigrations`, which writes lists and long lines that ruff would flag in every new migration; `django-migration-linter` checks them instead (`scripts/check.sh test`). |
| `COM812` | `lint.ignore` | Ruff's formatter adds the trailing commas, and [ruff's docs](https://docs.astral.sh/ruff/formatter/#conflicting-lint-rules) ask to turn the rule off beside it; `ruff format` warns while it is on. |
| `ARG001`-`ARG003` | the files listed in `pyproject.toml` | A framework passes the argument by name: Django error handlers (`exception=`) and password validators (`validate(password, user=None)`), pytest fixtures and hooks, and the `request` of a Ninja view. An argument a caller always passes positionally gets a leading underscore instead (`_hint`, `_exc`, `**_kwargs`). |

### `Any` that stays

Production code (`apps/`, `config/`, `core/`) names `Any` in two places, counted per file by the same ratchet (`typing.Any:<file>` rows in `suppressions-allowed.txt`): a new one fails `scripts/checks/suppressions.py`, and a count may only go down.

| `Any` | Where | Why it stays |
| --- | --- | --- |
| `dict[str, Any]` return of `parse_body` | `core/api/parsers.py` | Ninja's `Parser.parse_body` returns `DictStrAny`, and an override may not return less; a body can also be a list or a scalar, which no `dict` type says. No narrower return is accepted by mypy, pyright and ty together. |
| `dict[str, Any]` of `_openapi_schema` | `core/api/negotiation.py` | The document is Ninja's `OpenAPISchema`, a `dict[str, Any]`. A `Protocol` or `TypedDict` over it is rejected by ty (`unsound-return`) and pyright strict (it narrows the declared type and reports the `Unknown` members). |

Everything else mypy counts as `Any` in production code (`--any-exprs-report`) comes from a dependency, not from an annotation here. It is a type the dependency declares or does not declare, and the code that reads it narrows it or hands it on. By source, per module:

| Source | Modules | What is `Any` |
| --- | --- | --- |
| django-stubs | `apps/users/{admin,forms,managers,models,selectors,views,api/views}`, `core/{api/exceptions,api/throttling,cache_backend,errors,middleware,net}`, `config/urls` | `Model.pk`, `connection.settings_dict`, `request.META`, the signatures of `BaseCache` (`get`, `set`, `add`, `touch`, `incr`, `delete`, `has_key`) and `ModelAdmin.save_model`, `JsonResponse` and `HttpResponse` arguments, `static()`, `RedirectView.as_view`, model field descriptors. |
| django-allauth (ships no `py.typed`) | `apps/users/{adapters,forms,models,services,views}`, `config/urls`, `core/api/auth` | Every name imported from allauth, and the queries over its models (`EmailAddress`, `Authenticator`). |
| Django Ninja and Pydantic | `apps/users/api/views`, `core/api/{auth,exceptions,negotiation,parsers}` | The route and `paginate` decorators, `Field(...)`, `NinjaAPI.create_response`, `OpenAPISchema`. |
| typeshed and the standard library | `apps/users/{adapters,management/commands/*}`, `config/settings/production`, `core/{logging,sentry}` | `json.loads`, `json.dumps`, `globals()`, `dataclasses.field`, `replace` and `make_dataclass`, `LogRecord.__dict__`, `argparse.add_argument`, `importlib.import_module(...)` attributes, `CommandError(*args)`. |
| celery and sentry-sdk | `config/celery`, `core/{tasks,middleware}` | `Celery.config_from_object`, `kombu.serialization.dumps`, `sentry_sdk.is_initialized` and `set_tag`. |

`scripts/checks` reads TOML into `object` and narrows it; it is not production code, and holds no `Any` of its own.

## Model field annotations

Every model field carries its django-stubs generic type:

```python
name: CharField[str | int | Combinable, str] = CharField(max_length=255)
owner: ForeignKey[User | Combinable, User] = ForeignKey(User, on_delete=PROTECT)
```

Without the annotation ty and pyright see the field as `Unknown` and let any use of it pass.

- The two type arguments are the set and get types, the `_pyi_private_set_type` and `_pyi_private_get_type` of the field class in django-stubs.
- A nullable field adds `| None` to both. mypy's plugin fails when the annotation and `null=` disagree, so ty and pyright trust the annotation and mypy checks it.
- `scripts/checks/field_annotations.py` fails on an unannotated field in `apps/*/models.py`.
- A field that redeclares an attribute a base class already annotates takes its own field type too. django-stubs 6.1.2 annotates `AbstractBaseUser.is_active` as `bool | BooleanField[bool | Combinable, bool]`, and ty refuses an assignment such as `user.is_active = False` through that union, so `User.is_active` is `BooleanField[bool | Combinable, bool]`.
- With `from __future__ import annotations` the annotation has no effect at run time, and `makemigrations` ignores it.

This is a workaround with an expiry date; see [Tracked: model field annotations](#tracked-model-field-annotations).

## Upstream workarounds

These are the places where the code works around a limitation of django-stubs, a type checker, Django Ninja or another dependency. The ones with an upstream issue or pull request to wait for are in [Tracked upstream](#tracked-upstream): one table, a command to check each one, and what to remove when the fix ships. The rest are permanent: each comes with its reason and its source. Check this section whenever django-stubs, Django Ninja, ty or pyright is upgraded ([maintain-django-template](../.agents/skills/maintain-django-template/SKILL.md)).

### Tracked upstream

Run each row's check on every django-stubs or django-ninja upgrade ([maintain-django-template](../.agents/skills/maintain-django-template/SKILL.md), step 6). A merged pull request or a closed issue is not enough: the fix counts once it is in a release the template pins.

| Workaround | Where | Waits for | Check | When it ships |
| --- | --- | --- | --- | --- |
| Explicit generic annotations on every model field, and `scripts/checks/field_annotations.py` | `apps/*/models.py` | [typeddjango/django-stubs#3763](https://github.com/typeddjango/django-stubs/pull/3763), in a django-stubs release | `gh pr view 3763 -R typeddjango/django-stubs --json state,mergedAt`, then the release notes (`gh release list -R typeddjango/django-stubs --limit 3`) | Follow [Tracked: model field annotations](#tracked-model-field-annotations). |
| `core.api.auth.cookieAuth` overrides `__call__`, not `authenticate`, so a request without a staff session gets no user before Ninja's CSRF check: a write without valid credentials is a 401, not a CSRF 403 ([Django Ninja mechanisms](#django-ninja-mechanisms)) | `core/api/auth.py` | [vitalik/django-ninja#1464](https://github.com/vitalik/django-ninja/issues/1464), fixed by the open pull request [#1852](https://github.com/vitalik/django-ninja/pull/1852) | `gh pr view 1852 -R vitalik/django-ninja --json state,mergedAt`, then the release notes (`gh release list -R vitalik/django-ninja --limit 3`) | Bump django-ninja, override `authenticate` as the [Ninja guide](https://django-ninja.dev/guide/authentication/#multiple-authenticators) shows, keep `core/tests/http/test_csrf_and_credentials.py` passing, and drop the row in [Django Ninja mechanisms](#django-ninja-mechanisms). |
| `UserUpdateIn.name` is `str \| None` with `WithJsonSchema` and the `reject_null` validator: optional but not nullable. The published schema offers no `null`, and a `null` gets Pydantic's own `string_type` | `apps/users/api/views.py` | [vitalik/django-ninja#1655](https://github.com/vitalik/django-ninja/issues/1655): Ninja's `NinjaGenerateJsonSchema.default_schema` cannot encode Pydantic's `MISSING` default; open | `gh issue view 1655 -R vitalik/django-ninja --json state,closedAt` | Declare `name: str \| MISSING = Field(default=MISSING, max_length=255)`, delete `WithJsonSchema` and `reject_null`, and keep `apps/users/tests/http/test_views.py` passing |

### Tracked: model field annotations

- **What:** the explicit generic annotation on every model field ([Model field annotations](#model-field-annotations)) and its test.
- **Why:** django-stubs 6.1.2 types fields as `Field[_ST, _GT]` with no TypeVar defaults. Only the mypy plugin resolves them, so ty and pyright see `Unknown`. The django-stubs README calls pyright support "basic"; ty supports Django models only through django-types, not django-stubs.
- **Upstream:** [typeddjango/django-stubs#3763](https://github.com/typeddjango/django-stubs/pull/3763), "Resolve field nullability at the call site with `__init__` overloads". It removes `_pyi_private_set_type` and `_pyi_private_get_type`, and gives every field PEP 696 defaults that any checker can read. It replaces [#3317](https://github.com/typeddjango/django-stubs/pull/3317). The pull request warns that a bare annotation such as `x: models.IntegerField = models.IntegerField(null=True)` will be rejected; annotations with explicit type arguments, as here, stay valid.
- **When it ships:** check each django-stubs release for #3763. Once it is released:
  1. Bump django-stubs and django-stubs-ext.
  2. In a scratch copy, delete one field's annotation and confirm that all three checkers still infer its type: `reveal_type(user.public_id)` is `UUID` for ty, pyright and mypy, and `user.public_id.upper()` is an error.
  3. Delete every field annotation, `scripts/checks/field_annotations.py` and this section, and the rule in AGENTS.md.

### Permanent

| Workaround | Where | Reason | Source |
| --- | --- | --- | --- |
| `core/api/auth.py` in pyright's `standard` mode | `pyproject.toml` (`strict` leaves it out) | It imports django-allauth's Ninja security class, and django-allauth ships no types: strict mode asks for stubs (`reportMissingTypeStubs`). A local stub would be a second copy of allauth's API to keep in step. | django-allauth 65.23.0 and 65.23.1, the latest on PyPI on 2026-12-06 (no `py.typed` in the wheel) |
| `# noqa: N801` on `class cookieAuth` | `core/api/auth.py` | Ninja names an OpenAPI security scheme after its class, and the contract publishes `cookieAuth`; a CapWords name would rename the scheme, which oasdiff reports. | django-ninja 1.8.0 `ninja/openapi/schema.py` and its `master` branch on 2026-12-06 (`operation_security` uses the class `__name__`; no attribute overrides it) |

### Django Ninja mechanisms

Django Ninja mechanisms that differ from the example in the Ninja guide, each for a documented reason:

| Mechanism | Ninja guide | What the template does and why |
| --- | --- | --- |
| Session authentication | [Multiple authenticators](https://django-ninja.dev/guide/authentication/#multiple-authenticators), [CSRF](https://django-ninja.dev/guide/csrf/#session-django_auth-authentication) | Ninja checks CSRF before `authenticate` runs. `API_AUTH` tries `X-Session-Token` first, so a token request that also carries a session cookie never reaches that check. `core.api.auth.cookieAuth` extends `SessionAuthIsStaff` and overrides `__call__`, not `authenticate`: it returns no user when the request has no staff session, so a write without valid credentials is a 401, not a CSRF 403. The bug is [vitalik/django-ninja#1464](https://github.com/vitalik/django-ninja/issues/1464); the open fix, [#1852](https://github.com/vitalik/django-ninja/pull/1852), is not in 1.8.0. |
| `HEAD`, `OPTIONS`, `405` | [Handling multiple methods](https://django-ninja.dev/guide/operations/#handling-multiple-methods) | `core.api.negotiation.ApiContractMiddleware` answers them for every route, so operations declare their real method only. There are no duplicate `operationId`s, and `Allow` comes from the registered operations ([api.md#methods-and-status-codes](api.md#methods-and-status-codes)). |
| Throttles | [Custom throttles](https://django-ninja.dev/guide/throttling/#custom-throttles) | Ninja keeps one throttle instance per process and stores each check's state on it ([vitalik/django-ninja#1857](https://github.com/vitalik/django-ninja/pull/1857), open), so `core.api.throttling` checks each request on a copy held in a `ContextVar`, which each thread and asyncio task sees on its own. This relies on Ninja calling `wait()` right after `allow_request()` in the same thread or task (`ninja/operation.py` in 1.8.0). Ninja does not document that order: recheck it in `ninja/operation.py` on every Ninja upgrade (Ninja is pinned with `==`, so an upgrade is always a pull request). When #1857 ships, delete `PerRequestStateMixin`. |
| Schema and Swagger views | [Protecting the docs](https://django-ninja.dev/guide/openapi/#protecting-the-docs) | Ninja's own views, with `docs_decorator=staff_docs_required` (`core/api/auth.py`) instead of the guide's `staff_member_required`: it answers the API's JSON 401 and 403 instead of redirecting to the admin login, and accepts the `X-Session-Token`. |
| Parser errors | [Request parsers](https://django-ninja.dev/guide/parsers/) | Ninja wraps any parser error as `HttpError(400, "Cannot parse request body")`, which is the `parse_error` the API answers. `core.api.exceptions` reads `__cause__` only to keep the parser's own `415`. Ninja does not document that chaining; `core/tests/ninja/test_parsers.py` pins it. |
| `HttpError` codes | [Handling errors](https://django-ninja.dev/guide/errors/) | `core.api.exceptions` gives a plain `HttpError` the registered code of its status: Ninja 1.8.0 raises one only for a body it cannot parse (400, `parse_error`) and for a failed CSRF check (403, `permission_denied`); 404, 405, 406, 410, 412, 415 and 429 get theirs too, and 409, which has several codes, keeps `error`. Ninja does not document where it raises `HttpError`: on every Ninja upgrade, search its source for `HttpError(` and give a new raise site its code. |
| Validation error `loc` | [Handling errors](https://django-ninja.dev/guide/errors/) | A Ninja error `loc` starts with the parameter source, and a body `loc` also carries the body parameter's name (`ninja/params/models.py` in 1.8.0). `core.api.exceptions` drops that framework part, so `fields` is keyed by the schema's own field names. Ninja does not document the layout; `core/tests/ninja/test_validation_shape.py` pins it. |
| Schema and docs URL names | [OpenAPI docs](https://django-ninja.dev/guide/openapi/) | `core.api.negotiation` recognises Ninja's schema and docs views by their URL names, `openapi-json` and `openapi-view` (`ninja/openapi/urls.py` in 1.8.0), since they are not in the OpenAPI document. Ninja does not document the names; `core/tests/ninja/test_not_acceptable.py` pins them through the 406 of both pages. |
| Test client | [Testing: JSON body](https://django-ninja.dev/guide/testing/#json-body) | `ninja.testing.TestClient` needs `content_type="application/json"` next to `json=` in 1.8.0, unlike the guide, because `core.api.parsers` checks the content type. It only affects `tests/ninja/`. |
