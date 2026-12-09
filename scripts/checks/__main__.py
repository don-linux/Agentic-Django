"""Run every repository check; exit 1 when one reports a problem."""

from __future__ import annotations

import importlib
import os
import sys

import django

# The modules that need Django import it at module level: set up first.
CHECKS = (
    "artifacts",
    "cache_clear",
    "suppressions",
    "removed_support",
    "public_apis",
    "production_imports",
    "layers",
    "on_delete",
    "field_annotations",
    "test_imports",
    "type_checker_scopes",
    "bruno",
    "docs_anchors",
    "asvs_counts",
    "env_reference",
    "list_indexes",
    "route_names",
    "workflow_refs",
    "action_pins",
    "pins_agree",
    "workflow_permissions",
    "nginx_sample",
    "dockerfile_cache_order",
)


def main() -> int:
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
