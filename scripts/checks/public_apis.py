"""The project's code, tests included, imports only its dependencies' public API.

A module path with an ``internal`` or ``_private`` component, or an imported
``_name``, is a dependency's private API: it can change in any release without
a deprecation (allauth keeps such helpers under ``*.internal``; Ninja, Django
and Pydantic mark them with a leading underscore). ``importlib.import_module``
and ``__import__`` with a literal module count as imports. The project's code
is config/, apps/, core/, scripts/, manage.py and conftest.py, with their
tests.

Django also has public-looking modules and names that its reference does not
document, so no deprecation covers them either: UNDOCUMENTED lists the ones the
template has used. Their names are caught when imported or read as an
attribute; other attribute access is not typed here.
"""

from __future__ import annotations

import ast
from typing import TYPE_CHECKING

from scripts.checks import BASE_DIR

if TYPE_CHECKING:
    from pathlib import Path

SOURCES = ("config", "apps", "core", "scripts")
ROOT_MODULES = ("manage.py", "conftest.py")
FIRST_PARTY = {*SOURCES, "conftest", "manage", "__future__"}
IMPORT_CALLS = {"import_module", "__import__"}
# Not in Django's reference (docs/ref/): the reference of django.urls documents
# reverse, reverse_lazy and resolve, not these. The admin's
# delete confirmation builds on django.db.models.deletion.Collector, which is
# not documented either.
UNDOCUMENTED_MODULES = frozenset(
    {"django.core.handlers.exception", "django.db.models.deletion"}
)
UNDOCUMENTED_NAMES = frozenset({"get_resolver", "get_urlconf", "resolve_error_handler"})


def _is_private(part: str) -> bool:
    return part == "internal" or (part.startswith("_") and not part.startswith("__"))


def _imported_by_call(node: ast.Call) -> str | None:
    """The literal module of importlib.import_module("m") or __import__("m")."""
    func = node.func
    name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
    if name not in IMPORT_CALLS or not node.args:
        return None
    first = node.args[0]
    if isinstance(first, ast.Constant) and isinstance(first.value, str):
        return first.value
    return None


def _private_imports(source: str) -> list[str]:
    """`module`, `module:name` or `.name` for every private or undocumented use."""
    found = []
    for node in ast.walk(ast.parse(source)):
        pairs: list[tuple[str, str | None]]
        if isinstance(node, ast.Import):
            pairs = [(alias.name, None) for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            pairs = [(node.module, alias.name) for alias in node.names]
        elif isinstance(node, ast.Call) and (module := _imported_by_call(node)):
            pairs = [(module, None)]
        elif isinstance(node, ast.Attribute) and node.attr in UNDOCUMENTED_NAMES:
            found.append(f".{node.attr}")
            continue
        else:
            continue
        for module, name in pairs:
            parts = module.split(".")
            if parts[0] in FIRST_PARTY:
                continue
            if any(_is_private(part) for part in parts) or _is_undocumented(module):
                found.append(module)
            elif name is not None and (
                _is_private(name)
                or _is_undocumented(f"{module}.{name}")
                or (parts[0] == "django" and name in UNDOCUMENTED_NAMES)
            ):
                found.append(f"{module}:{name}")
    return found


def _is_undocumented(module: str) -> bool:
    return any(
        module == undocumented or module.startswith(f"{undocumented}.")
        for undocumented in UNDOCUMENTED_MODULES
    )


def _project_modules() -> list[Path]:
    return [
        path for source in SOURCES for path in sorted((BASE_DIR / source).rglob("*.py"))
    ] + [BASE_DIR / name for name in ROOT_MODULES]


RULE = "import only what a dependency documents"
# A smoke floor: the scan must keep reading the tests, where private helpers tempt.
MUST_SCAN = frozenset({"manage.py", "conftest.py", "core/tests/test_cache_backend.py"})


def problems() -> list[str]:
    modules = _project_modules()
    scanned = {path.relative_to(BASE_DIR).as_posix() for path in modules}
    found = [f"{name} was not scanned" for name in sorted(MUST_SCAN - scanned)]
    found += [
        f"{path.relative_to(BASE_DIR).as_posix()}: {', '.join(imports)}"
        for path in modules
        if (imports := _private_imports(path.read_text()))
    ]
    return found
