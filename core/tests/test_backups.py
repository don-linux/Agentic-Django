"""The daily database dump of docs/NEXT-STEPS.md#backups holds no session key."""

from __future__ import annotations

import re
from pathlib import Path

from django.apps import apps

NEXT_STEPS = Path(__file__).resolve().parents[2] / "docs" / "NEXT-STEPS.md"


def _documented_dump() -> str:
    section = NEXT_STEPS.read_text().partition("\n## Backups\n")[2]
    section = section.partition("\n## ")[0]
    (line,) = [line for line in section.splitlines() if "pg_dump" in line]
    return line


def test_the_dump_leaves_out_the_rows_of_every_table_with_session_keys() -> None:
    # A session key is a sign-in: a dump that kept one would sign its reader in.
    tables = {
        model._meta.db_table
        for model in apps.get_models()
        if any(field.name == "session_key" for field in model._meta.get_fields())
    }

    excluded = set(re.findall(r"--exclude-table-data=(\S+)", _documented_dump()))

    assert {"django_session", "usersessions_usersession"} <= tables
    assert excluded == tables
