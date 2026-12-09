"""The Bruno collection: runtime variables only, every request asserts, unique seq."""

from __future__ import annotations

import re
from collections import defaultdict

from scripts.checks import BASE_DIR

RULE = (
    "docs/development.md#bruno: use bru.setVar, which Bruno 4 never saves; "
    "every request asserts res.status; a folder's seq numbers are unique"
)
COLLECTION_SUFFIXES = {".yml", ".yaml", ".bru"}
# Bruno 4 writes each of these into an environment or collection file.
PERSISTING_CALL = re.compile(
    r"\bbru\.(?:(?:set|delete)(?:Env|GlobalEnv|Collection)Var"
    r"|deleteAll(?:Env|GlobalEnv|Collection)Vars)\s*\(",
)
REQUEST = re.compile(r"^  type: http$", re.MULTILINE)
STATUS_ASSERTION = re.compile(r"^ +- expression: res\.status$", re.MULTILINE)
SEQ = re.compile(r"^  seq: (\d+)$", re.MULTILINE)


def problems() -> list[str]:
    files = sorted(
        path
        for path in (BASE_DIR / "bruno").rglob("*")
        if path.suffix in COLLECTION_SUFFIXES
    )
    if not files:
        return ["no Bruno file was scanned"]
    found = [
        f"{path.relative_to(BASE_DIR).as_posix()}:{number}"
        for path in files
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if PERSISTING_CALL.search(line) and not line.lstrip().startswith("//")
    ]
    seqs: defaultdict[str, defaultdict[str, list[str]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for path in files:
        text = path.read_text(encoding="utf-8")
        if not REQUEST.search(text):
            continue
        name = path.relative_to(BASE_DIR).as_posix()
        if not STATUS_ASSERTION.search(text):
            found.append(f"{name}: no assertion on res.status")
        if match := SEQ.search(text):
            seqs[path.parent.relative_to(BASE_DIR).as_posix()][match[1]].append(name)
    found.extend(
        f"{folder}: seq {seq} is used by {', '.join(names)}"
        for folder, by_seq in sorted(seqs.items())
        for seq, names in sorted(by_seq.items())
        if len(names) > 1
    )
    return found
