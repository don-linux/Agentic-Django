"""
A test database per mutmut process; only mutmut loads this plugin.

[tool.mutmut] in pyproject.toml passes `-p core.tests.mutmut_databases`, so
`scripts/check.sh test` and a plain `pytest` never load it. mutmut runs one
pytest per mutant, several at once, in processes that are not pytest-xdist
workers, so pytest-django would give them all the same test database. Each one
claims a free slot under a lock and uses `test_<name>_m<slot>`. Under
pytest-xdist (mutmut's clean and stats runs) every worker already has its own
`test_<name>_gwN`. See docs/development.md#mutation-testing.
"""

from __future__ import annotations

import fcntl
import tempfile
from pathlib import Path
from typing import IO

import pytest
from django.conf import settings

SLOTS = 64
# The open lock files: each one holds its slot until pytest_unconfigure.
_held: list[IO[bytes]] = []


def _claim_slot() -> int:
    """Return a slot that no running process holds, and hold it."""
    folder = Path(tempfile.gettempdir()) / "mutmut-test-databases"
    folder.mkdir(exist_ok=True)
    for slot in range(SLOTS):
        handle = (folder / f"{slot}.lock").open("wb")
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            handle.close()
            continue
        _held.append(handle)
        return slot
    msg = f"All {SLOTS} mutmut test database slots are taken."
    raise RuntimeError(msg)


class MutmutDatabases:
    """Overrides pytest-django's django_db_modify_db_settings (docs: database.rst)."""

    # A classmethod: pytest 9 deprecates a session fixture on an instance
    # (docs.pytest.org deprecations, class-scoped fixture as instance method).
    @pytest.fixture(scope="session")
    @classmethod
    def django_db_modify_db_settings(
        cls,
        django_db_modify_db_settings_parallel_suffix: None,
        worker_id: str,
    ) -> None:
        """Rename the test databases of a process that is not a pytest-xdist worker."""
        if worker_id != "master":
            return
        slot = _claim_slot()
        for database in settings.DATABASES.values():
            test = database.setdefault("TEST", {})
            name = test.get("NAME") or f"test_{database['NAME']}"
            test["NAME"] = f"{name}_m{slot}"


def pytest_configure(config: pytest.Config) -> None:
    # A plugin named with -p loads before the ones installed packages register,
    # pytest-django among them, and of two plugins that define a fixture the one
    # registered last wins. Registered here, after every installed plugin, the
    # override wins.
    config.pluginmanager.register(MutmutDatabases(), "mutmut-databases")


def pytest_unconfigure(config: pytest.Config) -> None:
    # Closing the file releases its lock, and Python warns about a file left open.
    while _held:
        _held.pop().close()
