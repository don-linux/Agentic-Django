#!/usr/bin/env bash
# The lint and test gate for local runs and CI: `lint`, `test`, `openapi` (the
# docs/openapi.json drift check that ends `lint`), or lint then test with no
# argument. `cookbook` runs them on a copy of the template with every recipe of
# docs/cookbook/ pasted in. See docs/development.md#checks.
set -euo pipefail

cd "$(dirname "$0")/.."
# The settings CI uses; docs/openapi.json is generated with them.
export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings.test}"

run_lint() {
    echo "== ruff"
    ruff check .
    ruff format --check .
    echo "== dependencies"
    deptry .
    echo "== mypy"
    mypy .
    echo "== import contracts"
    # [tool.importlinter] in pyproject.toml; docs/ARCHITECTURE.md#import-contracts.
    lint-imports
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

run_cookbook() {
    echo "== cookbook"
    COOKBOOK_DIR="$(mktemp -d)"
    trap 'rm -rf -- "$COOKBOOK_DIR"' EXIT
    git ls-files -z --cached --others --exclude-standard |
        tar --create --null --files-from=- | tar --extract --directory "$COOKBOOK_DIR"
    scripts/cookbook.py "$COOKBOOK_DIR"
    cd "$COOKBOOK_DIR"
    ruff check --quiet --select I --fix .
    python manage.py makemigrations
    python manage.py export_openapi_schema --api config.api.api --indent 2 >docs/openapi.json
    scripts/check.sh
}

case "${1:-all}" in
    lint) run_lint ;;
    test) run_test ;;
    openapi) run_openapi ;;
    cookbook) run_cookbook ;;
    all)
        run_lint
        run_test
        ;;
    *)
        echo "usage: $0 [lint|test|openapi|cookbook]" >&2
        exit 2
        ;;
esac
