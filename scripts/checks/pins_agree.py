"""A tool or image pinned in several files has the same pin in every one.

Dependabot updates some copies and not others: images referenced by
COPY --from, service images in workflows, the uv and gitleaks hooks, and
anything named only in a command or a doc. Two copies of ruff, uv or Postgres
that disagree mean CI, the image and a developer's machine run different
versions, so the pull request that moves one copy fails until it moves the
rest. Every pin listed here must also be found: a pattern that no longer
matches is a problem, not a pass. See docs/ci.md#tool-pins and
docs/ci.md#image-pins.
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import PurePath

from scripts.checks._files import read_text
from scripts.checks._files import source_files

RULE = "pin each tool and image the same way in every file that names it"

# label -> (file, pattern whose group 1 is the pin). Each must match once or more.
TOOL_PINS: dict[str, tuple[tuple[str, str], ...]] = {
    "uv": (
        (".github/actions/setup-python-env/action.yml", r'^\s+version:\s*"([^"]+)"'),
        (".pre-commit-config.yaml", r"astral-sh/uv-pre-commit\n\s+rev:\s*v?(\S+)"),
        ("docker/dev/Dockerfile", r"ghcr\.io/astral-sh/uv:([^@\s]+)@"),
        ("docker/prod/Dockerfile", r"ghcr\.io/astral-sh/uv:([^@\s]+)@"),
    ),
    "ruff": (
        (".pre-commit-config.yaml", r"astral-sh/ruff-pre-commit\n\s+rev:\s*v?(\S+)"),
        ("pyproject.toml", r'"ruff==([^"]+)"'),
    ),
    "django-upgrade": (
        (".pre-commit-config.yaml", r"adamchainz/django-upgrade\n\s+rev:\s*v?(\S+)"),
        ("pyproject.toml", r'"django-upgrade==([^"]+)"'),
    ),
    "gitleaks": (
        (".pre-commit-config.yaml", r"gitleaks/gitleaks\n\s+rev:\s*v?(\S+)"),
        (".github/workflows/ci.yml", r'GITLEAKS_VERSION:\s*"([^"]+)"'),
    ),
    "pre-commit": (
        (".github/workflows/ci.yml", r"uvx pre-commit@(\S+)"),
        ("docs/development.md", r"uv tool install pre-commit==(\S+)"),
    ),
    "Bruno CLI": (
        (".github/workflows/ci.yml", r"@usebruno/cli@(\S+)"),
        ("docs/development.md", r"@usebruno/cli@(\S+)"),
    ),
    "oasdiff": (
        (".github/workflows/ci.yml", r'OASDIFF_VERSION:\s*"([^"]+)"'),
        ("docs/api.md", r"\(oasdiff ([0-9][^,\s]*), the version in `ci.yml`\)"),
    ),
    "lychee": (
        (".github/workflows/ci.yml", r"lycheeVersion:\s*(\S+)"),
        (".github/workflows/links.yml", r"lycheeVersion:\s*(\S+)"),
    ),
    "graphify": (
        (".agents/skills/graphify/SKILL.md", r"graphifyy==([^`\s]+)"),
        (".agents/skills/graphify/SKILL.md", r"Pin ([0-9][^,\s]*), the version tested"),
        ("docs/development.md", r"graphifyy==([^`\s]+)"),
    ),
}

IMAGE_LINE = re.compile(r"^\s*image:\s*['\"]?([^\s'\"#]+)", re.MULTILINE)
DOCKERFILE_IMAGE = re.compile(r"^(?:FROM|COPY --from=)\s*(\S+)", re.MULTILINE)
# repository[:tag][@digest]; a local stage name (base, builder) has neither.
IMAGE_REF = re.compile(r"^(?P<repo>[^:@\s]+(?::\d+)?(?:/[^:@\s]+)*)(?P<pin>[:@]\S+)$")


def _image_files() -> list[str]:
    return [
        name
        for name in source_files()
        if PurePath(name).name == "Dockerfile"
        or (
            name.startswith(("docker/", ".github/workflows/", ".devcontainer/"))
            and name.endswith((".yml", ".yaml"))
        )
    ]


def _images(name: str, text: str) -> list[tuple[str, str]]:
    pattern = DOCKERFILE_IMAGE if PurePath(name).name == "Dockerfile" else IMAGE_LINE
    found: list[tuple[str, str]] = []
    for ref in pattern.findall(text):
        # ${...}: the image compose builds here; not pinned anywhere else.
        if "${" in ref or not (match := IMAGE_REF.match(ref)):
            continue
        found.append((match.group("repo"), ref))
    return found


def _tool_pins() -> tuple[dict[str, dict[str, set[str]]], list[str]]:
    pins: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    missing: list[str] = []
    for label, places in TOOL_PINS.items():
        for name, pattern in places:
            text = read_text(name) or ""
            values = re.findall(pattern, text, re.MULTILINE)
            if not values:
                missing.append(f"{label}: no pin found in {name}")
            for value in values:
                pins[label][value].add(name)
    return pins, missing


def _image_pins() -> dict[str, dict[str, set[str]]]:
    pins: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for name in _image_files():
        for repo, ref in _images(name, read_text(name) or ""):
            pins[repo][ref].add(name)
    return pins


def problems() -> list[str]:
    tools, found = _tool_pins()
    for label, values in sorted(tools.items()) + sorted(_image_pins().items()):
        if len(values) > 1:
            found.append(
                f"{label}: "
                + "; ".join(
                    f"{value} in {', '.join(sorted(names))}"
                    for value, names in sorted(values.items())
                )
            )
    return found
