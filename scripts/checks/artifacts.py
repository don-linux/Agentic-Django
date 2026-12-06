"""No working artefact is tracked: audit notes, round folders, logs, editor state.

The repository ships the template. Work notes and run output live outside it.
"""

from __future__ import annotations

import re

from scripts.checks._files import source_files

RULE = "keep work notes, logs and editor state out of the repository"
DENIED = re.compile(
    r"""(?ix)
    (^|/)(
        fase\d[^/]*                              # FASE0-R2.md and friends
      | ronda\d*/.*                              # round folders
      | r\d+-(work|mut|repo|report)/.*           # audit copies
      | (auditoria|prompt|handoff|respuesta|veredicto|lotes|reacomodo)[-_][^/]*
      | [^/]*\.(log|orig|rej|bak|swp|tmp)
      | \.vscode/.* | \.idea/.* | \.DS_Store
      | mutants/.* | \.coverage(\..*)? | htmlcov/.* | [^/]*\.sqlite3
    )$
    """,
)


def problems() -> list[str]:
    return [f"{name} is tracked" for name in source_files() if DENIED.search(name)]
