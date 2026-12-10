"""A parametrize decorator lists at least two cases."""

from __future__ import annotations

import ast

from scripts.checks import BASE_DIR

RULE = "docs/development.md#test-layout"
FEWEST_CASES = 2


def _cases(decorator: ast.Call) -> ast.expr | None:
    # pytest.mark.parametrize(argnames, argvalues), either by position or keyword.
    if len(decorator.args) > 1:
        return decorator.args[1]
    return next((k.value for k in decorator.keywords if k.arg == "argvalues"), None)


def _single_case_lines(source: str) -> list[int]:
    # One case makes the argument names indirection around one value, and a
    # branch on them dead code: a plain test says the same.
    lines = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        for decorator in node.decorator_list:
            if not (
                isinstance(decorator, ast.Call)
                and isinstance(decorator.func, ast.Attribute)
                and decorator.func.attr == "parametrize"
            ):
                continue
            cases = _cases(decorator)
            if (
                isinstance(cases, (ast.List, ast.Tuple))
                and len(cases.elts) < FEWEST_CASES
            ):
                lines.append(decorator.lineno)
    return lines


def problems() -> list[str]:
    found = []
    for path in sorted(
        [
            *BASE_DIR.glob("apps/*/tests/**/*.py"),
            *(BASE_DIR / "core").rglob("tests/**/*.py"),
        ]
    ):
        name = path.relative_to(BASE_DIR).as_posix()
        found += [
            f"{name}:{line}: parametrize with one case: write a plain test"
            for line in _single_case_lines(path.read_text(encoding="utf-8"))
        ]
    return found
