"""Every model field carries its django-stubs generic annotation (ty, pyright)."""

from __future__ import annotations

import ast

from scripts.checks import BASE_DIR

RULE = "docs/typing.md#model-field-annotations"
FIELD_SUFFIXES = ("Field", "ForeignKey", "OneToOneField", "ManyToManyField")


def _callee_name(node: ast.expr) -> str:
    if isinstance(node, ast.Attribute):
        return node.attr
    if isinstance(node, ast.Name):
        return node.id
    return ""


def problems() -> list[str]:
    paths = [*BASE_DIR.glob("apps/*/models.py"), *BASE_DIR.glob("apps/*/models/*.py")]
    found = []
    for path in sorted(paths):
        for cls in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(cls, ast.ClassDef):
                continue
            for node in cls.body:
                if (
                    isinstance(node, ast.Assign)
                    and isinstance(node.value, ast.Call)
                    and _callee_name(node.value.func).endswith(FIELD_SUFFIXES)
                ):
                    names = ", ".join(ast.unparse(t) for t in node.targets)
                    found.append(
                        f"{path.relative_to(BASE_DIR)}:{node.lineno}: "
                        f"{cls.name}.{names} is not annotated"
                    )
    return found
