"""No new suppression: fix the cause instead (docs/typing.md#permanent).

A suppression is a `noqa`, a type-checker ignore, a ShellCheck, hadolint or
zizmor directive, a skipped, xfailed or deselected test, a rule a
[tool.ruff.lint.per-file-ignores] entry turns off
(counted as `pyproject.toml[<glob>]`), or an explicit `Any` in the code of
apps/, config/ and core/ (counted as `typing.Any:<file>`; tests and migrations
are free to use it). SUPPRESSIONS_ALLOWED lists the ones the
template has, by file and count: the count may only go down, and an entry that
is no longer needed fails too, so the list shrinks. So does a per-file-ignores
rule that no file it covers breaks: ruff reports an unused `noqa` (RUF100), but
not an unused per-file-ignores entry.
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
from pathlib import PurePath

import yaml

from scripts.checks import BASE_DIR
from scripts.checks import _toml
from scripts.checks._files import read_text
from scripts.checks._files import source_files

RULE = (
    "no new noqa, type-checker ignore, linter directive, skip, xfail or "
    "--deselect; fix the cause"
)
SUPPRESSION = re.compile(
    r"#\s*(ruff:\s*)?noqa\b"
    r"|#\s*(type|pyright|pyrefly|ty|mypy):\s*ignore\b"
    r"|\bpytest\.(mark\.)?(skip|skipif|xfail)\b"
    r"|\bpytest\.importorskip\b"
    r"|--deselect\b"
    r"|#\s*shellcheck\s+disable="
    r"|#\s*hadolint\s+ignore="
    r"|#\s*zizmor:\s*ignore\b"
)
SCANNED_SUFFIXES = {".py", ".toml", ".cfg", ".ini", ".sh", ".yml", ".yaml"}
SCANNED_NAMES = {"Dockerfile"}
ALLOWED_FILE = BASE_DIR / "scripts" / "checks" / "suppressions-allowed.txt"
THIS_FILE = "scripts/checks/suppressions.py"
# The prose that explains the ignore syntax, not a suppression.
EXPLAINED = re.compile(r"^\s*#\s.*`#\s*(type|pyright|pyrefly|ty):\s*ignore")


def counts() -> dict[str, int]:
    found: dict[str, int] = {}
    for name in source_files():
        path = PurePath(name)
        scanned = path.suffix in SCANNED_SUFFIXES or path.name in SCANNED_NAMES
        if not scanned or name == THIS_FILE:
            continue
        text = read_text(name)
        if text is None:
            continue
        hits = sum(
            len(SUPPRESSION.findall(line))
            for line in text.splitlines()
            if not EXPLAINED.match(line)
        )
        if hits:
            found[name] = hits
    return found | per_file_ignores() | excluded_files() | explicit_any()


def _is_production(name: str) -> bool:
    return (
        PurePath(name).suffix == ".py"
        and name.split("/", maxsplit=1)[0] in {"apps", "config", "core"}
        and "/tests/" not in name
        and "/migrations/" not in name
        and PurePath(name).name != "conftest.py"
    )


def _uses_of_any(source: str) -> int:
    """How many times the code names typing.Any: `Any` or `typing.Any`."""
    return sum(
        (isinstance(node, ast.Name) and node.id == "Any")
        or (isinstance(node, ast.Attribute) and node.attr == "Any")
        for node in ast.walk(ast.parse(source))
    )


def explicit_any() -> dict[str, int]:
    """Count the explicit `Any` of each production file."""
    found: dict[str, int] = {}
    for name in source_files():
        text = read_text(name) if _is_production(name) else None
        if text is not None and (hits := _uses_of_any(text)):
            found[f"typing.Any:{name}"] = hits
    return found


def _lint() -> _toml.Table:
    tool = _toml.table(_toml.read(BASE_DIR / "pyproject.toml")["tool"])
    return _toml.table(_toml.table(tool["ruff"])["lint"])


def _ignores() -> dict[str, list[str]]:
    """Each per-file-ignores glob (extend- included) and the rules it turns off."""
    lint = _lint()
    found: dict[str, list[str]] = {}
    for key in ("per-file-ignores", "extend-per-file-ignores"):
        for glob, codes in _toml.table(lint.get(key, {})).items():
            found.setdefault(glob, []).extend(_toml.strings(codes))
    return found


def per_file_ignores() -> dict[str, int]:
    """Count the rules each per-file-ignores glob turns off, and the global ones.

    A rule in lint.ignore or lint.extend-ignore is off everywhere, counted as
    `pyproject.toml[lint.ignore]`.
    """
    lint = _lint()
    found = {
        f"pyproject.toml[{glob}]": len(codes) for glob, codes in _ignores().items()
    }
    everywhere = sum(
        len(_toml.strings(lint.get(key, []))) for key in ("ignore", "extend-ignore")
    )
    if everywhere:
        found["pyproject.toml[lint.ignore]"] = everywhere
    return found


def excluded_files() -> dict[str, int]:
    """Count the patterns that keep files from ruff or from a pre-commit hook."""
    ruff = _toml.table(
        _toml.table(_toml.read(BASE_DIR / "pyproject.toml")["tool"])["ruff"]
    )
    found = {
        "pyproject.toml[extend-exclude]": sum(
            len(_toml.strings(ruff.get(key, [])))
            for key in ("exclude", "extend-exclude")
        )
    }
    config = yaml.safe_load((BASE_DIR / ".pre-commit-config.yaml").read_text())
    hooks = [hook for repo in config["repos"] for hook in repo["hooks"]]
    found[".pre-commit-config.yaml[exclude]"] = sum(
        "exclude" in entry for entry in [config, *hooks]
    )
    return {name: count for name, count in found.items() if count}


def _violations_without_ignores() -> list[tuple[str, str]]:
    """(file, rule) of every ruff violation with per-file-ignores emptied.

    `scripts/check.sh lint` runs `ruff check .` first, so these are exactly the
    violations the per-file-ignores entries hide.
    """
    report = subprocess.run(
        [
            "/usr/bin/env",
            "ruff",
            "check",
            "--no-cache",
            "--exit-zero",
            "--output-format=json",
            "--config=lint.per-file-ignores = {}",
            ".",
        ],
        cwd=BASE_DIR,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return [
        (PurePath(item["filename"]).relative_to(BASE_DIR).as_posix(), item["code"])
        for item in json.loads(report)
    ]


def _covers(glob: str, name: str) -> bool:
    # Ruff matches a pattern against the path from the project root and, for a
    # pattern without a slash, against the file name too.
    path = PurePath(name)
    return path.full_match(glob) or ("/" not in glob and path.name == glob)


def unused_ignores() -> list[str]:
    """Per-file-ignores rules that no violation in the files they cover needs."""
    hidden = _violations_without_ignores()
    return [
        f"pyproject.toml[{glob}]: {selector} turns off nothing; drop it"
        for glob, selectors in _ignores().items()
        for selector in selectors
        if not any(
            code.startswith(selector) and _covers(glob, name) for name, code in hidden
        )
    ]


def allowed() -> dict[str, int]:
    rows = (
        line.split()
        for line in ALLOWED_FILE.read_text().splitlines()
        if line.strip() and not line.startswith("#")
    )
    return {name: int(count) for count, name in rows}


def problems() -> list[str]:
    now, before = counts(), allowed()
    found = [
        f"{name}: {count} suppressions, {before.get(name, 0)} allowed"
        for name, count in sorted(now.items())
        if count > before.get(name, 0)
    ]
    found += [
        f"{name}: {before[name]} allowed but {now.get(name, 0)} left; lower the count"
        for name in sorted(before)
        if now.get(name, 0) < before[name]
    ]
    return found + unused_ignores()
