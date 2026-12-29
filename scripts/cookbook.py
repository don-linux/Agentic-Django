#!/usr/bin/env python
"""
Paste every recipe of docs/cookbook/ into a copy of the template, as a project would.

`scripts/check.sh cookbook` makes the copy, runs this and checks the result. How a
block is read: docs/cookbook/README.md.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

SOURCES = (
    # The Order that some recipes extend.
    Path(".agents/skills/add-model-endpoint/SKILL.md"),
    *sorted(Path("docs/cookbook").glob("*.md")),
)
BLOCK = re.compile(r"^```(\w+)\n# (\S+[./]\S+)\n(.*?)^```$", re.MULTILINE | re.DOTALL)
PACKAGES = re.compile(r"^cookbook = \[\n(.*?)^\]\n", re.MULTILINE | re.DOTALL)


def edited(text: str, diff: str) -> str:
    # An editor strips the space that marks an empty line as unchanged.
    diff = re.sub(r"^\n", " \n", diff, flags=re.MULTILINE)
    for hunk in diff.split("@@\n"):
        lines = hunk.splitlines(keepends=True)
        old = "".join(line[1:] for line in lines if line[0] != "+")
        if text.count(old) != 1:
            msg = f"the file does not have these lines once:\n{old}"
            raise ValueError(msg)
        text = text.replace(old, "".join(line[1:] for line in lines if line[0] != "-"))
    return text


def paste(project: Path) -> None:
    for source in SOURCES:
        for language, name, code in BLOCK.findall(source.read_text()):
            path = project / name
            try:
                if language == "diff":
                    path.write_text(edited(path.read_text(), code))
                else:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    # "x": two recipes cannot write the same file.
                    with path.open("x") as file:
                        file.write(code)
            except (OSError, ValueError) as error:
                error.add_note(f"{source}: {name}")
                raise


def add_apps_and_packages(project: Path) -> None:
    """Do what the recipes leave to the reader (docs/cookbook/README.md)."""
    settings = project / "config/settings/base.py"
    for app in sorted(path.parent for path in project.glob("apps/*/models.py")):
        (app / "migrations").mkdir(exist_ok=True)
        for folder in (app, *app.glob("**/")):
            (folder / "__init__.py").touch()
        if not (app / "apps.py").exists():
            (app / "apps.py").write_text(
                "from django.apps import AppConfig\n\n\n"
                f"class {app.name.title()}Config(AppConfig):\n"
                f'    name = "apps.{app.name}"\n'
            )
            users = '    "apps.users",\n'
            settings.write_text(
                settings.read_text().replace(users, f'{users}    "apps.{app.name}",\n')
            )
    pyproject = project / "pyproject.toml"
    text = pyproject.read_text()
    dependencies = "\ndependencies = [\n"
    pyproject.write_text(
        text.replace(dependencies, dependencies + "".join(PACKAGES.findall(text)))
    )


if __name__ == "__main__":
    paste(Path(sys.argv[1]))
    add_apps_and_packages(Path(sys.argv[1]))
