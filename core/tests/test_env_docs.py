"""The defaults docs/environment/production.md promises are the ones the code uses."""

from __future__ import annotations

import re
from pathlib import Path

from pydantic import SecretStr

from config.settings.env import BaseEnv
from config.settings.env import ProductionEnv

DOC = Path(__file__).resolve().parents[2] / "docs" / "environment" / "production.md"
# A table row whose Default column is one literal: | `NAME` | No | `value` | ...
ROW = re.compile(r"^\| `([A-Z0-9_]+)` \| (?:Yes|No) \| `([^`]*)` \|", re.MULTILINE)
# Rows whose default is not the field's own, with where it comes from instead.
ELSEWHERE = {
    "VALKEY_URL": "docker/prod compose passes it; production requires a value",
    "DJANGO_CACHE_KEY_PREFIX": "an empty prefix falls back to base.py's",
    "DJANGO_SERVER_EMAIL": "unset, base.py uses DJANGO_DEFAULT_FROM_EMAIL",
}


def _documented() -> dict[str, str]:
    return dict(ROW.findall(DOC.read_text()))


def _code_defaults() -> dict[str, object]:
    # production.py reads both models; its own fields override base.py's.
    fields = {**BaseEnv.model_fields, **ProductionEnv.model_fields}
    return {name: field.default for name, field in fields.items()}


def _comparable(value: object) -> object:
    # The doc writes 1 for 1.0 and 30000 for 30_000.
    text = value.get_secret_value() if isinstance(value, SecretStr) else str(value)
    try:
        return float(text)
    except ValueError:
        return text


def test_every_documented_default_is_the_one_the_settings_use() -> None:
    code = _code_defaults()
    documented = {
        name: value
        for name, value in _documented().items()
        if name in code and name not in ELSEWHERE
    }

    assert documented, DOC
    assert {name: _comparable(code[name]) for name in documented} == {
        name: _comparable(value) for name, value in documented.items()
    }
