"""
Every docs/<file>.md#<anchor> pointer outside Markdown names a real heading.

lychee checks the Markdown links (docs/ci.md#docs-lint); this covers code,
Compose, scripts and env examples.
"""

from __future__ import annotations

import re
import subprocess
from functools import cache
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
SKIPPED_SUFFIXES = {".md", ".pyc", ".zip", ".png", ".ico"}
# A smoke floor: the scan must keep finding the pointers the code holds.
MIN_POINTERS = 50
POINTER = re.compile(r"\bdocs/([A-Za-z0-9_./-]+\.md)#([A-Za-z0-9_-]+)")
HEADING = re.compile(r"^#{1,6} +(.+?) *#* *$")


def _sources(root: Path) -> list[Path]:
    # What git calls source: tracked files plus untracked ones the ignore rules
    # keep. Run artefacts (coverage data, caches) are ignored, so a test worker
    # creating and deleting them while this reads can never race the scan.
    listed = subprocess.run(
        [
            "/usr/bin/env",
            "git",
            "ls-files",
            "--cached",
            "--others",
            "--exclude-standard",
            "-z",
        ],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.split("\0")
    return sorted(
        root / name
        for name in listed
        if name
        and Path(name).suffix not in SKIPPED_SUFFIXES
        and (root / name).is_file()
    )


def _pointers() -> list[tuple[str, str, str]]:
    found = set()
    for path in _sources(BASE_DIR):
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue
        for doc, anchor in POINTER.findall(text):
            found.add((str(path.relative_to(BASE_DIR)), doc, anchor))
    return sorted(found)


@cache
def _anchors(doc: str) -> frozenset[str]:
    # GitHub's slugs: lower case, punctuation dropped, spaces to "-", "-1" on repeats.
    seen: dict[str, int] = {}
    anchors = set()
    in_fence = False
    for line in (BASE_DIR / "docs" / doc).read_text().splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
        match = None if in_fence else HEADING.match(line)
        if match is None:
            continue
        slug = re.sub(r"[^\w\- ]", "", match.group(1).lower()).replace(" ", "-")
        count = seen.get(slug, 0)
        seen[slug] = count + 1
        anchors.add(slug if count == 0 else f"{slug}-{count}")
    return frozenset(anchors)


def _repo(root: Path) -> Path:
    """A git repository with one tracked file and an ignore rule for coverage data."""
    subprocess.run(["/usr/bin/env", "git", "init", "--quiet"], cwd=root, check=True)
    (root / ".gitignore").write_text(".coverage.*\n")
    (root / "settings.py").write_text("# docs/api.md#paths\n")
    subprocess.run(
        ["/usr/bin/env", "git", "add", ".gitignore", "settings.py"],
        cwd=root,
        check=True,
    )
    return root


def test_sources_skip_what_git_ignores(tmp_path: Path) -> None:
    # A test run creates and deletes ignored files (coverage data of each
    # worker) while the scan reads; they are not source.
    root = _repo(tmp_path)
    (root / ".coverage.host.pid1.x").write_text("# docs/api.md#paths\n")

    assert _sources(root) == [root / ".gitignore", root / "settings.py"]


def test_sources_include_a_new_file_git_does_not_ignore(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    (root / "views.py").write_text("# docs/api.md#error-codes\n")

    assert _sources(root) == [
        root / ".gitignore",
        root / "settings.py",
        root / "views.py",
    ]


def test_there_are_pointers_to_check() -> None:
    assert len(_pointers()) > MIN_POINTERS


def test_every_docs_pointer_names_a_real_heading() -> None:
    broken = [
        f"{source}: docs/{doc} does not exist"
        if not (BASE_DIR / "docs" / doc).is_file()
        else f"{source}: docs/{doc} has no #{anchor}"
        for source, doc, anchor in _pointers()
        if not (BASE_DIR / "docs" / doc).is_file() or anchor not in _anchors(doc)
    ]

    assert not broken, "Docs pointers to missing headings:\n" + "\n".join(broken)
