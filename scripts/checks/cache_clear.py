"""No `cache.clear()` outside conftest.py (docs/ARCHITECTURE.md).

On Valkey, clear() is FLUSHDB: it wipes sessions, rate limits and throttles,
whatever the key prefix. The check parses the code, so a comment, a docstring or
a string that names the call passes; a call such as `cache.clear()`,
`caches["default"].clear()` or `self.cache.clear()` fails. Only conftest.py
empties the (in-memory) test caches.
"""

from __future__ import annotations

import ast
from pathlib import PurePath

from scripts.checks._files import read_text
from scripts.checks._files import source_files

RULE = (
    "cache.clear() is only allowed in conftest.py: on Valkey it is FLUSHDB. "
    "Delete the keys you wrote with cache.delete_many()"
)
ALLOWED_FILE = "conftest.py"


def _receiver_name(node: ast.expr) -> str | None:
    # `caches["default"]` is judged by `caches`.
    if isinstance(node, ast.Subscript):
        node = node.value
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _is_cache_clear(node: ast.Call) -> bool:
    if not (isinstance(node.func, ast.Attribute) and node.func.attr == "clear"):
        return False
    name = _receiver_name(node.func.value)
    return name is not None and name.endswith(("cache", "caches"))


def problems() -> list[str]:
    found: list[str] = []
    for name in source_files():
        path = PurePath(name)
        if path.suffix != ".py" or path.name == ALLOWED_FILE:
            continue
        text = read_text(name)
        if text is None:
            continue
        found += [
            f"{name}:{node.lineno}: {ast.unparse(node)}"
            for node in ast.walk(ast.parse(text, filename=name))
            if isinstance(node, ast.Call) and _is_cache_clear(node)
        ]
    return found
