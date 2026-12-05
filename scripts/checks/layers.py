"""Services and selectors take keyword-only plain values and know nothing of HTTP."""

from __future__ import annotations

import ast

from scripts.checks import BASE_DIR

RULE = "docs/ARCHITECTURE.md#services-and-selectors"
LAYERS = ("services", "selectors")
HTTP_MODULES = ("django.http", "ninja")
HTTP_PARAMETERS = frozenset({"request", "response"})


def _function_violations(tree: ast.Module) -> list[str]:
    found = []
    for node in tree.body:
        if not isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef):
            continue
        if node.name.startswith("_"):
            continue
        arguments = node.args
        if arguments.posonlyargs or arguments.args or arguments.vararg:
            found.append(f"{node.lineno}: {node.name} takes positional arguments")
        names = {argument.arg for argument in arguments.kwonlyargs}
        if arguments.kwarg is not None:
            names.add(arguments.kwarg.arg)
        if names & HTTP_PARAMETERS:
            found.append(f"{node.lineno}: {node.name} takes a transport object")
    return found


def _import_violations(tree: ast.Module) -> list[str]:
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            modules = [node.module or ""]
        else:
            continue
        if any(
            module == banned or module.startswith(f"{banned}.")
            for module in modules
            for banned in HTTP_MODULES
        ):
            found.append(f"{node.lineno}: imports {', '.join(modules)}")
    return found


def problems() -> list[str]:
    paths = sorted(
        path
        for layer in LAYERS
        for pattern in (f"apps/*/{layer}.py", f"apps/*/{layer}/*.py")
        for path in BASE_DIR.glob(pattern)
    )
    if not paths:
        return ["no services.py or selectors.py was found"]
    found = []
    for path in paths:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        found += [
            f"{path.relative_to(BASE_DIR).as_posix()}:{violation}"
            for violation in _function_violations(tree) + _import_violations(tree)
        ]
    return found
