"""A tool pinned in several files has one version. See docs/ci.md#tool-pins."""

from __future__ import annotations

import re
import tomllib
from collections import defaultdict
from pathlib import Path

import pytest

BASE_DIR = Path(__file__).resolve().parents[2]
IMAGES_IN = (
    *("docker/*/Dockerfile", "docker/*/compose.yaml"),
    *(".github/workflows/*.yml", "scripts/*.sh"),
)
DIGEST_PINNED = re.compile(r"([a-z0-9./-]+):[\w.-]+@sha256:[0-9a-f]{64}")
# Where each version is written. Dependabot moves some of them, never all.
TOOLS = {
    "gitleaks": {
        ".github/workflows/ci.yml": r'GITLEAKS_VERSION: "([\d.]+)"',
        ".pre-commit-config.yaml": r"/gitleaks\n +rev: v([\d.]+)",
    },
    "python": {
        ".github/actions/setup-python-env/action.yml": r'python-version: "([\d.]+)"',
        "docker/dev/Dockerfile": r"FROM python:([\d.]+)-slim@",
        "docker/prod/Dockerfile": r"FROM python:([\d.]+)-slim@",
    },
    "ruff": {
        ".pre-commit-config.yaml": r"/ruff-pre-commit\n +rev: v([\d.]+)",
        "pyproject.toml": r'"ruff==([\d.]+)"',
    },
    "uv": {
        ".github/actions/setup-python-env/action.yml": r' version: "([\d.]+)"',
        ".pre-commit-config.yaml": r"/uv-pre-commit\n +rev: ([\d.]+)",
        "docker/dev/Dockerfile": r"/uv:([\d.]+)@",
        "docker/prod/Dockerfile": r"/uv:([\d.]+)@",
    },
}


def test_an_image_has_one_version() -> None:
    text = "\n".join(
        path.read_text()
        for pattern in IMAGES_IN
        for path in sorted(BASE_DIR.glob(pattern))
    )
    versions: dict[str, set[str]] = defaultdict(set)
    for name in set(DIGEST_PINNED.findall(text)):
        # Every mention: one without a digest differs from the others.
        versions[name].update(re.findall(rf"\b{re.escape(name)}:([\w.@:-]+)", text))

    assert {"postgres", "python", "valkey/valkey"} <= versions.keys()
    assert {name: found for name, found in versions.items() if len(found) > 1} == {}


@pytest.mark.parametrize("tool", TOOLS)
def test_a_tool_has_one_version(tool: str) -> None:
    found = {
        path: re.findall(pattern, (BASE_DIR / path).read_text())
        for path, pattern in TOOLS[tool].items()
    }

    assert all(len(versions) == 1 for versions in found.values()), found
    assert len({versions[0] for versions in found.values()}) == 1, found


def test_only_django_stubs_chooses_the_version_of_mypy() -> None:
    # With a pin of its own, Dependabot fails on each mypy that django-stubs does not
    # support yet (docs/ci.md#dependabot).
    project = tomllib.loads((BASE_DIR / "pyproject.toml").read_text())
    names = [name.partition("==")[0] for name in project["dependency-groups"]["dev"]]

    assert "django-stubs[compatible-mypy]" in names
    assert "mypy" not in names
