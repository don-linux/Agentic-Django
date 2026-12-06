"""Read a TOML file as `object` and narrow it, so no `Any` leaves tomllib."""

from __future__ import annotations

import tomllib
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

type Table = dict[str, object]


def read(path: Path) -> Table:
    return tomllib.loads(path.read_text())


def table(value: object) -> Table:
    if not isinstance(value, dict):
        msg = f"expected a TOML table, got {type(value).__name__}"
        raise TypeError(msg)
    return {str(key): item for key, item in value.items()}


def tables(value: object) -> list[Table]:
    if not isinstance(value, list):
        msg = f"expected an array of tables, got {type(value).__name__}"
        raise TypeError(msg)
    return [table(item) for item in value]


def strings(value: object) -> list[str]:
    if not isinstance(value, list):
        msg = f"expected an array of strings, got {type(value).__name__}"
        raise TypeError(msg)
    return [text(item) for item in value]


def text(value: object) -> str:
    if not isinstance(value, str):
        msg = f"expected a TOML string, got {type(value).__name__}"
        raise TypeError(msg)
    return value
