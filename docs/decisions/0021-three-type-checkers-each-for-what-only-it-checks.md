# 0021. Three type checkers, each for what only it checks

- Status: Accepted
- Date: 2026-12-04

## Context

Two type checkers ran on every change: mypy with the django-stubs plugin, and pyright in `standard` mode with `strict` mode on the API layer. ty, Astral's type checker, checks the whole repository in a fraction of a second, where mypy and pyright take seconds each. It checks what neither of them does: Pydantic models natively (an assignment to a frozen field), an explicit `Any` returned where a type is promised (`unsound-return`), and the newest typeshed.

ty does not replace either of them:

- It has no plugins, and supports Django models only through django-types. With django-stubs it reads the stubs as plain types: it sees a model field through its explicit annotation, but not the settings, the ORM lookups or `pk`. Only mypy's django-stubs plugin checks those.
- It treats `Unknown` as `Any` (the gradual guarantee) and never reports it. The API layer must be free of `Unknown` types, and only pyright's `strict` mode checks that.

## Decision

- **ty checks the whole repository**, first in `scripts/check.sh lint` (`[tool.ty]` in `pyproject.toml`). `@override` (`missing-override-decorator`), `deprecated`, a suppression without a rule (`blanket-ignore-comment`) and an unused one (`unused-ignore-comment`) are errors, and it reads only its own `# ty: ignore[rule]`. On the API layer and the Sentry hooks it also refuses `unsound-return` and `missing-type-argument`.
- **mypy with the django-stubs plugin checks the whole repository**, and the domain layer with the rest of `--strict`: the settings, the ORM, `pk`, untyped calls and returned `Any`.
- **pyright checks only the API layer and the Sentry hooks** (`include` in `[tool.pyright]`), in `strict` mode: no `Unknown` type. ty and mypy check the rest of the repository.
- **django-stubs stays.** The latest release of django-types, the stubs ty supports for models, predates Django 6.1, and mypy's plugin ships with django-stubs.
- **A false positive of ty** that no real type fixes gets a per-line `# ty: ignore[rule]`, with an issue upstream and a row in [Tracked upstream](../typing.md#tracked-upstream). No rule is switched off by path.

The rules are in [docs/typing.md](../typing.md) and [AGENTS.md](../../AGENTS.md#commands).

## Consequences

- `scripts/check.sh lint` is faster than with two checkers: ty adds a fraction of a second, and pyright takes about a third of its whole-repository time.
- Outside the API layer, three checks of pyright's `standard` mode that neither ty nor mypy makes are gone: a read of a `NotRequired` key of a `TypedDict` without a check, an `except` clause that can never be reached, and an unhashable dictionary key.
- In the editor, ty is the language server (the `astral-sh.ty` extension, running the pinned ty) next to the mypy extension. pyright's strict check shows only in `scripts/check.sh lint` and CI.
- A line that several checkers flag carries one comment for each, mypy's first ([typing.md#suppressions](../typing.md#suppressions)).
- `User.is_active` is annotated with its own field type, as the other fields: ty refuses an assignment through the union django-stubs gives `AbstractBaseUser.is_active` ([typing.md#model-field-annotations](../typing.md#model-field-annotations)).
- The dev image names its virtualenv in `VIRTUAL_ENV`: ty looks for an active environment before a project's `.venv`, and the bind mount brings the host's `.venv` into `/app` ([with-docker.md#running-as-root](../development/with-docker.md#running-as-root)).
- `core/tests/test_type_checker_scopes.py` fails when a `[[tool.ty.overrides]]` glob or a pyright `include` entry matches no file, since neither checker warns, and when the two scopes differ. pyright's `include` matches no directory through a single `*`, so it says `apps/**/api`.
- Each checker checks something the others do not ([typing.md#what-each-one-catches](../typing.md#what-each-one-catches)): dropping one takes a new record.

## Alternatives

- **ty alone, or ty and mypy.** Rejected: no checker would refuse an `Unknown` type in the API layer.
- **ty instead of mypy.** Rejected: nothing would check the settings, the ORM lookups or `pk`.
- **django-types instead of django-stubs, for ty's built-in Django support.** Rejected: it lags Django releases, and mypy would lose its plugin.
- **`unsound-return` and `missing-type-argument` on the whole repository.** Rejected: ty sees a model's `objects` as `Manager[Unknown]`, so a new domain model would raise false positives on `.get()` and `.create()`. On the domain, mypy's `warn_return_any` with the plugin already checks what a function returns.
- **`possibly-unresolved-reference` at `error`.** Rejected: ty keeps it off for its false positives, and mypy's `possibly-undefined` already reports a variable that may be unbound.
- **Two checkers, without ty.** Rejected: ty catches mistakes neither of the others sees, at almost no cost in time.
- **pyright in `standard` mode on the whole repository as well.** Rejected: it repeats most of what ty and mypy check, adds about five seconds to every lint run, and needs a suppression on `User.is_active` (it holds a redeclared class variable to the base's union) and on every factory's nested `Meta`. The three checks it alone makes outside the API layer are above.
