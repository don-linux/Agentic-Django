"""The production Dockerfile keeps its layers in the order the build cache needs.

Docker reuses a layer only while every layer before it is unchanged, so what
changes least comes first (https://docs.docker.com/build/cache/optimize/). In
docker/prod/Dockerfile the dependencies install from the manifests alone, before
any application file; the runtime stage copies the virtual environment first,
then the code, then runs collectstatic, then copies the container's scripts, then
declares the release metadata. See docs/deploy.md#image-build-cache.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from scripts.checks import BASE_DIR

if TYPE_CHECKING:
    from collections.abc import Callable

RULE = "keep the layers of docker/prod/Dockerfile in cache order"
DOCKERFILE = "docker/prod/Dockerfile"
MANIFESTS = frozenset({"pyproject.toml", "uv.lock"})
UV_CACHE_MOUNT = "--mount=type=cache,target=/root/.cache/uv"
SCRIPTS = "docker/prod/"
COPIES = frozenset({"COPY", "ADD"})
AS_KEYWORD_POSITION = 2


@dataclass(frozen=True)
class Instruction:
    stage: str
    name: str
    args: str


def _instructions(text: str) -> list[Instruction]:
    stage = ""
    found: list[Instruction] = []
    # A backslash joins a line to the next; comment lines inside are dropped.
    for raw in re.sub(r"\\\n(?:[ \t]*#[^\n]*\n)*", " ", text).splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        name, _, args = line.partition(" ")
        name = name.upper()
        if name == "FROM":
            words = args.split()
            named = len(words) > AS_KEYWORD_POSITION
            stage = words[-1] if named and words[-2].lower() == "as" else ""
        found.append(Instruction(stage, name, args.strip()))
    return found


def _sources(instruction: Instruction) -> list[str]:
    """What a COPY takes from the build context; empty for COPY --from."""
    words = instruction.args.split()
    if any(word.startswith("--from=") for word in words):
        return []
    return [word for word in words if not word.startswith("--")][:-1]


def _index(
    found: list[Instruction], stage: str, matches: Callable[[Instruction], bool]
) -> int | None:
    for index, item in enumerate(found):
        if item.stage == stage and matches(item):
            return index
    return None


def _runs_collectstatic(item: Instruction) -> bool:
    # The command, not a throwaway value named after it (POSTGRES_DB=collectstatic).
    return item.name == "RUN" and "manage.py collectstatic" in item.args


def _whole_context(found: list[Instruction]) -> list[str]:
    return [
        f"{DOCKERFILE}: `{item.name} {item.args}` copies the whole context; copy "
        "the manifests, then each folder, in the order they change"
        for item in found
        if item.name in COPIES and {".", "./"} & set(_sources(item))
    ]


def _dependencies(found: list[Instruction]) -> list[str]:
    install = _index(
        found, "builder", lambda i: i.name == "RUN" and "uv sync" in i.args
    )
    if install is None:
        return [f"{DOCKERFILE}: the builder never runs uv sync"]
    out: list[str] = []
    run = found[install].args
    if UV_CACHE_MOUNT not in run:
        out.append(f"{DOCKERFILE}: uv sync lacks the cache mount {UV_CACHE_MOUNT}")
    if "--no-install-project" not in run:
        out.append(
            f"{DOCKERFILE}: uv sync installs the project; pass --no-install-project "
            "so the dependency layer depends on the manifests only"
        )
    out.extend(
        f"{DOCKERFILE}: `{item.name} {item.args}` comes before uv sync; only "
        f"{' and '.join(sorted(MANIFESTS))} may, or every code change reinstalls "
        "the dependencies"
        for item in found[:install]
        if item.stage == "builder"
        and item.name in COPIES
        and set(_sources(item)) - MANIFESTS
    )
    return out


def _runtime_order(found: list[Instruction]) -> list[str]:
    venv = _index(
        found,
        "runtime",
        lambda i: i.name == "COPY" and "--from=builder" in i.args and ".venv" in i.args,
    )
    collect = _index(found, "runtime", _runs_collectstatic)
    if venv is None:
        return [f"{DOCKERFILE}: the runtime stage never copies the builder's .venv"]
    if collect is None:
        return [f"{DOCKERFILE}: the runtime stage never runs collectstatic"]
    out: list[str] = []
    for index, item in enumerate(found):
        sources = _sources(item)
        if item.stage != "runtime" or item.name not in COPIES or not sources:
            continue
        if index < venv:
            out.append(
                f"{DOCKERFILE}: `{item.name} {item.args}` comes before the copy of "
                "the .venv; a code change would rebuild the dependencies' layer"
            )
        if sources == [SCRIPTS] and index < collect:
            out.append(
                f"{DOCKERFILE}: `COPY {SCRIPTS}` comes before collectstatic; after "
                "it, a script edit keeps the collected files"
            )
        if sources != [SCRIPTS] and index > collect:
            out.append(
                f"{DOCKERFILE}: `{item.name} {item.args}` comes after "
                "collectstatic, which needs the code"
            )
    return out


def _release_metadata(found: list[Instruction]) -> list[str]:
    release = re.compile(r"APP_(?:RELEASE|NAME|SOURCE_URL)\b")
    out = [
        f"{DOCKERFILE}: `{item.name} {item.args}` is in the builder; release "
        "metadata there changes every layer after it, so declare it in the "
        "runtime stage"
        for item in found
        if item.stage == "builder"
        and item.name in {"ARG", "ENV"}
        and release.match(item.args)
    ]
    collect = _index(found, "runtime", _runs_collectstatic)
    out.extend(
        f"{DOCKERFILE}: `{item.name} {item.args}` comes before collectstatic; a "
        "new value on every commit would rerun it"
        for index, item in enumerate(found)
        if item.stage == "runtime"
        and item.name in {"ARG", "ENV"}
        and release.match(item.args)
        and collect is not None
        and index < collect
    )
    return out


def problems() -> list[str]:
    path = BASE_DIR / DOCKERFILE
    if not path.is_file():
        return [f"{DOCKERFILE}: not found"]
    found = _instructions(path.read_text(encoding="utf-8"))
    stages = {item.stage for item in found}
    if not {"builder", "runtime"} <= stages:
        return [f"{DOCKERFILE}: expected a builder stage and a runtime stage"]
    return [
        *_whole_context(found),
        *_dependencies(found),
        *_runtime_order(found),
        *_release_metadata(found),
    ]
