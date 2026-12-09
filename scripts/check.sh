#!/usr/bin/env bash
# The lint and test gate for local runs and CI: `lint`, `test`, `reversible`,
# `openapi` (the docs/openapi.json drift check that ends `lint`), or lint then
# test with no argument. `mutmut [pattern]` runs mutation testing, never by
# default. See docs/development.md#checks.
set -euo pipefail

cd "$(dirname "$0")/.."
# The settings CI uses; docs/openapi.json is generated with them.
export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings.test}"

run_lint() {
    echo "== ruff"
    ruff check .
    ruff format --check .
    echo "== cache.clear()"
    # On Valkey clear() is FLUSHDB: it wipes sessions, rate limits and throttles,
    # whatever the key prefix. Only conftest.py empties the (in-memory) test caches.
    python scripts/forbid_cache_clear.py apps core config
    echo "== repository checks"
    # scripts/checks/: layout, conventions, docs and config (docs/development.md#repository-checks).
    python -m scripts.checks
    echo "== ty"
    # The fastest checker first; mypy and pyright then check what only they check
    # (docs/typing.md).
    ty check
    echo "== mypy"
    mypy .
    echo "== pyright"
    pyright
    echo "== import contracts"
    # [tool.importlinter] in pyproject.toml; docs/ARCHITECTURE.md#import-contracts.
    lint-imports
    echo "== django-upgrade"
    find . \( -path ./.git -o -path ./.venv -o -path './.*_cache' -o -path ./staticfiles -o -path ./media \) -prune \
        -o -name '*.py' -exec django-upgrade --target-version 6.1 --check {} +
    run_openapi
}

run_openapi() {
    echo "== OpenAPI schema"
    # A private directory per run (mktemp -d, in $TMPDIR), removed on exit even
    # after a failure: parallel runs never share the export, and a file left at
    # a fixed path is never read or overwritten.
    OPENAPI_CHECK_DIR="$(mktemp -d)"
    trap 'rm -rf -- "$OPENAPI_CHECK_DIR"' EXIT
    local schema="$OPENAPI_CHECK_DIR/openapi.json"
    python manage.py export_openapi_schema --api config.api.api --indent 2 >"$schema"
    if ! diff -u docs/openapi.json "$schema"; then
        echo "docs/openapi.json is out of date. Regenerate it with:" >&2
        echo "  python manage.py export_openapi_schema --settings config.settings.test --api config.api.api --indent 2 > docs/openapi.json" >&2
        return 1
    fi
}

run_test() {
    echo "== migrations"
    python manage.py makemigrations --check --dry-run
    echo "== migration lint"
    python manage.py lintmigrations --warnings-as-errors
    echo "== pytest"
    # One pytest-xdist worker per CPU core. Coverage follows the workers
    # (patch = ["subprocess"] in pyproject.toml), each to its own data file,
    # combined before the report.
    coverage erase
    coverage run -m pytest -n auto
    coverage combine --quiet
    coverage report
}

# Throwaway names only (ci, test, ci_*, test_*): unapplying users unapplies
# every app that depends on it. See docs/ci.md#reversible-migrations.
is_throwaway_database() {
    case "$1" in
        ci|test|ci_*|test_*) return 0 ;;
        *) return 1 ;;
    esac
}

run_reversible() {
    # Always the test settings. Never inherit local or production from the shell.
    export DJANGO_SETTINGS_MODULE=config.settings.test
    echo "== reversible migrations"
    local db_name
    db_name="$(python -c "
import django

django.setup()
from django.conf import settings

print(settings.DATABASES['default']['NAME'])
")"
    if ! is_throwaway_database "$db_name"; then
        echo "scripts/check.sh reversible refuses to run against database '$db_name'." >&2
        echo "It unapplies local migrations and would wipe a development database." >&2
        echo "Point DATABASE_URL or POSTGRES_DB at a throwaway name (ci, test, or starting with ci_ / test_)." >&2
        return 1
    fi
    local app
    for app in $(python scripts/local_apps_with_migrations.py); do
        python manage.py migrate --noinput
        python manage.py migrate "$app" zero --noinput
        python manage.py migrate --noinput
    done
}

run_mutmut() {
    echo "== mutmut"
    # [tool.mutmut] in pyproject.toml. It needs the same PostgreSQL and Valkey as
    # the tests. A pattern such as "core.errors*" runs only the mutants whose
    # names match, and leaves the rest "not checked": list only those it ran.
    # See docs/development.md#mutation-testing.
    mutmut run "$@"
    mutmut results | awk '!/: not checked$/'
}

case "${1:-all}" in
    lint) run_lint ;;
    test) run_test ;;
    reversible) run_reversible ;;
    openapi) run_openapi ;;
    mutmut)
        shift
        run_mutmut "$@"
        ;;
    all)
        run_lint
        run_test
        ;;
    *)
        echo "usage: $0 [lint|test|reversible|openapi|mutmut [pattern]]" >&2
        exit 2
        ;;
esac
