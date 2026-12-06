"""Repository checks that `scripts/check.sh lint` runs: `python -m scripts.checks`.

Each module has a `problems()` that returns one line per broken rule. They check
the repository (layout, conventions, docs, config), not the product, so they run
in the lint job instead of the test suite (docs/development.md#repository-checks).
"""

from __future__ import annotations

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
