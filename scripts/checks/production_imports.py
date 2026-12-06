"""Every module the app imports at load time ships in the production image.

docker/prod/Dockerfile installs `uv sync --locked --no-dev`: a package that only
the dev group brings in is missing there, and Django fails at setup. Django also
imports each dotted path of INSTALLED_APPS and MIDDLEWARE at setup, so those
strings count as load-time imports of the settings that production loads.
"""

from __future__ import annotations

import ast
import re
import sys
from importlib.metadata import packages_distributions
from pathlib import Path
from typing import TYPE_CHECKING

from scripts.checks import _toml

if TYPE_CHECKING:
    from scripts.checks._toml import Table

BASE_DIR = Path(__file__).resolve().parents[2]
SOURCES = ("config", "apps", "core")
SETTINGS_DIR = BASE_DIR / "config" / "settings"
# uv.lock marks the package built from the repository root with one of these.
ROOT_SOURCES = ({"virtual": "."}, {"editable": "."})


def _normalize(name: str) -> str:
    # PEP 503: runs of "-", "_" and "." are one "-", in lower case.
    return re.sub(r"[-_.]+", "-", name).lower()


def _read_toml(name: str) -> Table:
    return _toml.read(BASE_DIR / name)


def _root_package(lock: Table, project_name: str) -> Table:
    """The lock entry for [project].name, installed from the repository root."""
    roots = [
        p for p in _toml.tables(lock["package"]) if p.get("source") in ROOT_SOURCES
    ]
    matching = [
        p
        for p in roots
        if _normalize(_toml.text(p["name"])) == _normalize(project_name)
    ]
    if len(matching) != 1:
        found = sorted(_toml.text(p["name"]) for p in roots)
        msg = f"uv.lock has no root package {project_name!r}; roots: {found}"
        raise LookupError(msg)
    return matching[0]


def _production_closure(
    lock: Table | None = None, project: Table | None = None
) -> set[str]:
    """Names uv installs without the dev group: the root's dependencies, with extras."""
    lock = _read_toml("uv.lock") if lock is None else lock
    project = _read_toml("pyproject.toml") if project is None else project
    packages: dict[str, list[Table]] = {}
    for package in _toml.tables(lock["package"]):
        packages.setdefault(_normalize(_toml.text(package["name"])), []).append(package)
    root = _root_package(lock, _toml.text(_toml.table(project["project"])["name"]))
    pending = _toml.tables(root.get("dependencies", []))
    seen: set[tuple[str, str]] = set()
    closure: set[str] = set()
    while pending:
        requirement = pending.pop()
        name = _normalize(_toml.text(requirement["name"]))
        extras = _toml.strings(requirement.get("extra", []))
        for key in [(name, ""), *((name, extra) for extra in extras)]:
            if key in seen:
                continue
            seen.add(key)
            closure.add(name)
            for package in packages[name]:
                if key[1]:
                    optional = _toml.table(package.get("optional-dependencies", {}))
                    pending += _toml.tables(optional.get(key[1], []))
                else:
                    pending += _toml.tables(package.get("dependencies", []))
    return closure


def _imports_by_path(target: ast.expr) -> bool:
    # Django imports these settings' strings at setup; *_APPS feed INSTALLED_APPS.
    return isinstance(target, ast.Name) and (
        target.id in {"INSTALLED_APPS", "MIDDLEWARE"} or target.id.endswith("_APPS")
    )


def _strings(node: ast.AST) -> set[str]:
    return {
        child.value.split(".")[0]
        for child in ast.walk(node)
        if isinstance(child, ast.Constant) and isinstance(child.value, str)
    }


def _dotted_path_imports(tree: ast.Module) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(map(_imports_by_path, node.targets)):
            found |= _strings(node.value)
        elif isinstance(node, ast.AugAssign | ast.AnnAssign) and node.value:
            if _imports_by_path(node.target):
                found |= _strings(node.value)
        elif (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and _imports_by_path(node.func.value)
        ):
            for argument in node.args:
                found |= _strings(argument)
    return found


def _load_time_imports(tree: ast.Module) -> set[str]:
    found = _dotted_path_imports(tree)
    for node in tree.body:
        if isinstance(node, ast.Import):
            found |= {alias.name.split(".")[0] for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            found.add(node.module.split(".")[0])
    return found


def _production_settings() -> set[Path]:
    """production.py and the settings modules it imports, relative, at load time."""
    found: set[Path] = set()
    pending = [SETTINGS_DIR / "production.py"]
    while pending:
        path = pending.pop()
        if path in found:
            continue
        found.add(path)
        for node in ast.parse(path.read_text()).body:
            if isinstance(node, ast.ImportFrom) and node.level == 1:
                names = [node.module] if node.module else [a.name for a in node.names]
                pending += [
                    SETTINGS_DIR / f"{name.split('.')[0]}.py"
                    for name in names
                    if (SETTINGS_DIR / f"{name.split('.')[0]}.py").exists()
                ]
    return found


def _app_modules() -> list[Path]:
    production_settings = _production_settings()
    return [
        path
        for source in SOURCES
        for path in sorted((BASE_DIR / source).rglob("*.py"))
        if "tests" not in path.parts
        and (path.parent != SETTINGS_DIR or path in production_settings)
    ]


def _missing_from_production(paths: list[Path], production: set[str]) -> dict[str, str]:
    """Map each load-time import outside the production closure to a file using it."""
    distributions = packages_distributions()
    local = set(SOURCES)
    missing: dict[str, str] = {}
    for path in paths:
        tree = ast.parse(path.read_text(), filename=str(path))
        for module in _load_time_imports(tree):
            if module in local or module in sys.stdlib_module_names:
                continue
            owners = {_normalize(d) for d in distributions.get(module, [])}
            if owners and not owners & production:
                missing[module] = path.name
    return missing


RULE = "a load-time import must ship with uv sync --no-dev"
TYPE_CHECKERS = frozenset({"ty", "mypy", "pyright", "django-stubs"})


def problems() -> list[str]:
    production = _production_closure()
    found = [
        f"{path}: imports {module} at load time, not a production dependency"
        for module, path in sorted(
            _missing_from_production(_app_modules(), production).items()
        )
    ]
    # config/settings/base.py calls django_stubs_ext.monkeypatch() at load time.
    if "django-stubs-ext" not in production:
        found.append("django-stubs-ext is not a production dependency")
    if "django" not in production:
        found.append("the closure misread uv.lock: django is not in it")
    found += [
        f"{name} is a production dependency"
        for name in sorted(TYPE_CHECKERS & production)
    ]
    return found
