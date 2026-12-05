"""
The ignore rules keep secrets and editor files out without hiding source files.

See .gitignore.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

SOURCES = (
    "core/static/_logo.svg",
    "docs/.diagram.svg",
    "scripts/_restore.sql",
    "apps/tags/models.py",
    "apps/users/api/tags/views.py",
)
SECRETS = (
    ".env",
    ".env.local",
    "docker/prod/.env",
    "apps/users/.models.py.swp",
    "apps/users/.models.py.swo",
    "tags",
    "media/avatar.png",
    "id_ed25519",
    "deploy/id_dsa",
    "secrets.yaml",
    "credentials.json",
    "config/credentials.json",
    "certs/server.pem",
    "deploy/tls.key",
)
CACHES = (
    ".mypy_cache/3.14/cache.db",
    ".import_linter_cache/contracts.json",
    ".pytest_cache/v/cache/nodeids",
    ".ruff_cache/0.15.0/state",
    # uv build writes sdists and wheels here.
    "dist/project-0.1.0.tar.gz",
    # npm install writes packages here.
    "node_modules/.package-lock.json",
    # mutmut run copies the source and its results here.
    "mutants/core/errors.py",
)


def _ignored(paths: tuple[str, ...]) -> set[str]:
    """Return the paths the ignore rules match, in one git call."""
    git = shutil.which("git")
    if git is None or not (ROOT / ".git").exists():
        pytest.skip("needs a git checkout")
    result = subprocess.run(  # noqa: S603
        [git, "check-ignore", "--no-index", "--stdin"],
        cwd=ROOT,
        input="".join(f"{path}\n" for path in paths),
        capture_output=True,
        text=True,
        check=False,
    )
    # 0: some path is ignored, 1: none is; anything else is a git error.
    assert result.returncode in {0, 1}, result.stderr
    return set(result.stdout.splitlines())


def test_source_files_are_not_ignored() -> None:
    ignored = sorted(_ignored(SOURCES))

    assert not ignored, f"Source files the ignore rules hide: {ignored}"


def test_secrets_and_editor_files_stay_ignored() -> None:
    missed = sorted(set(SECRETS) - _ignored(SECRETS))

    assert not missed, f"Secrets or editor files not ignored: {missed}"


def test_tool_caches_and_build_output_stay_ignored() -> None:
    missed = sorted(set(CACHES) - _ignored(CACHES))

    assert not missed, f"Tool caches or build output not ignored: {missed}"
