"""Workflows start read-only; write and OIDC tokens never reach a pull request.

The GITHUB_TOKEN of a job can push packages, write attestations or, with
id-token: write, sign as the repository with Sigstore. Each workflow therefore
sets read-only permissions at its top, and a job asks for more only in a
workflow that no pull request triggers (today only publish.yml). A workflow
that signs also builds without the shared GitHub Actions layer cache, which
pull request runs write into. See docs/supply-chain.md#publishing.
"""

from __future__ import annotations

import re

import yaml

from scripts.checks._files import read_text
from scripts.checks._files import source_files

RULE = (
    "keep workflow permissions read-only, grant write only off pull requests, "
    "and sign nothing built from the shared cache"
)
PULL_REQUEST_EVENTS = frozenset({"pull_request", "pull_request_target", "workflow_run"})
READ_ONLY = frozenset({"read", "none"})
GHA_CACHE = re.compile(r"cache-(?:from|to):\s*type=gha")


def _triggers(workflow: dict[object, object]) -> set[str]:
    # YAML 1.1 reads a bare `on` key as the boolean True.
    on = workflow.get("on", workflow.get(True))
    if isinstance(on, str):
        return {on}
    if isinstance(on, list):
        return {str(event) for event in on}
    if isinstance(on, dict):
        return {str(event) for event in on}
    return set()


def _writes(permissions: object) -> list[str]:
    if permissions is None:
        return []
    if isinstance(permissions, str):
        return [] if permissions == "read-all" else [permissions]
    if isinstance(permissions, dict):
        return [
            f"{scope}: {level}"
            for scope, level in permissions.items()
            if str(level) not in READ_ONLY
        ]
    return [str(permissions)]


def _problems(name: str, text: str) -> list[str]:
    workflow = yaml.safe_load(text)
    if not isinstance(workflow, dict):
        return [f"{name}: not a workflow"]
    found: list[str] = []
    if "permissions" not in workflow:
        found.append(f"{name}: no top-level permissions")
    top = _writes(workflow.get("permissions"))
    found += [f"{name}: top-level {grant}" for grant in top]
    on_pull_requests = bool(_triggers(workflow) & PULL_REQUEST_EVENTS)
    jobs = workflow.get("jobs")
    for job_name, job in jobs.items() if isinstance(jobs, dict) else []:
        if not isinstance(job, dict):
            continue
        grants = _writes(job.get("permissions"))
        if on_pull_requests:
            found += [
                f"{name}: job {job_name} grants {grant} on pull requests"
                for grant in grants
            ]
        if "id-token: write" in grants and GHA_CACHE.search(yaml.safe_dump(job)):
            found.append(f"{name}: job {job_name} signs with the type=gha cache")
    return found


def problems() -> list[str]:
    return [
        problem
        for name in source_files()
        if name.startswith(".github/workflows/")
        and name.endswith((".yml", ".yaml"))
        and (text := read_text(name)) is not None
        for problem in _problems(name, text)
    ]
