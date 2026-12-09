"""Run every repository check; exit 1 when one reports a problem."""

from __future__ import annotations

import importlib
import os
import pkgutil
import sys

import django

from scripts import checks

# Every module of the package is a check, the _helpers and this runner aside: a
# new rule cannot be left out of the run.
CHECKS = tuple(
    sorted(
        module.name
        for module in pkgutil.iter_modules(checks.__path__)
        if not module.name.startswith("_")
    )
)


def main() -> int:
    # The modules that need Django import it at module level: set up first.
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.test")
    django.setup()
    failed = 0
    for name in CHECKS:
        module = importlib.import_module(f"scripts.checks.{name}")
        found: list[str] = module.problems()
        if found:
            failed += 1
            sys.stdout.write(f"== {name}: {module.RULE}\n")
            sys.stdout.write("".join(f"  {line}\n" for line in found))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
