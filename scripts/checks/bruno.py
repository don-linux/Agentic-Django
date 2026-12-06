"""Bruno scripts keep what they capture in runtime variables, never in a file."""

from __future__ import annotations

import re

from scripts.checks import BASE_DIR

RULE = "docs/development.md#bruno: use bru.setVar, which Bruno 4 never saves"
COLLECTION_SUFFIXES = {".yml", ".yaml", ".bru"}
# Bruno 4 writes each of these into an environment or collection file.
PERSISTING_CALL = re.compile(
    r"\bbru\.(?:(?:set|delete)(?:Env|GlobalEnv|Collection)Var"
    r"|deleteAll(?:Env|GlobalEnv|Collection)Vars)\s*\(",
)


def problems() -> list[str]:
    files = sorted(
        path
        for path in (BASE_DIR / "bruno").rglob("*")
        if path.suffix in COLLECTION_SUFFIXES
    )
    if not files:
        return ["no Bruno file was scanned"]
    return [
        f"{path.relative_to(BASE_DIR).as_posix()}:{number}"
        for path in files
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if PERSISTING_CALL.search(line) and not line.lstrip().startswith("//")
    ]
