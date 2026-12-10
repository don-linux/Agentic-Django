"""Every repository file a Markdown page names exists.

A renamed script or module leaves the page pointing at a file an agent then
looks for in vain. The cookbook names the files a recipe adds, which do not
exist until a project follows it, so it is skipped; so are the files the
operator creates next to the Compose files.
"""

from __future__ import annotations

import re
from pathlib import PurePath

from scripts.checks import BASE_DIR
from scripts.checks._files import read_text
from scripts.checks._files import source_files

RULE = "a Markdown page names a repository file that does not exist"
# A smoke floor: the scan must keep finding the paths the pages name.
MIN_PATHS = 300
PATH = re.compile(
    r"(?<![\w/.-])((?:apps|config|core|docker|scripts|templates|bruno|\.github)/"
    r"[\w./-]*\.(?:py|sh|ya?ml|txt|toml|json|conf))"
)
SKIPPED_DIRS = ("docs/cookbook/",)
# Created by the operator, never committed: see the secret files section of
# docs/security.md and the managed services section of docs/deploy.md.
OPERATOR_FILES = frozenset(
    {"docker/prod/compose.secrets.yaml", "docker/prod/compose.override.yaml"}
)


def problems() -> list[str]:
    paths = sorted(
        {
            (name, path)
            for name in source_files()
            if PurePath(name).suffix == ".md"
            and not name.startswith(SKIPPED_DIRS)
            and (text := read_text(name)) is not None
            for path in PATH.findall(text)
        }
    )
    found = [] if len(paths) > MIN_PATHS else [f"only {len(paths)} paths found"]
    found.extend(
        f"{name}: {path} does not exist"
        for name, path in paths
        if path not in OPERATOR_FILES and not (BASE_DIR / path).is_file()
    )
    return found
