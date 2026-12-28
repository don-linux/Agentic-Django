"""The daily database dump of docker/prod/backup.sh holds no session key."""

from __future__ import annotations

import re
from pathlib import Path

from django.apps import apps

SCRIPT = Path(__file__).resolve().parents[2] / "docker" / "prod" / "backup.sh"


def test_the_dump_leaves_out_the_rows_of_every_table_with_session_keys() -> None:
    # A session key is a sign-in: a dump that kept one would sign its reader in.
    tables = {
        model._meta.db_table
        for model in apps.get_models()
        if any(field.name == "session_key" for field in model._meta.get_fields())
    }

    excluded = set(re.findall(r"--exclude-table-data=(\S+)", SCRIPT.read_text()))

    assert {"django_session", "usersessions_usersession"} <= tables
    assert excluded == tables
