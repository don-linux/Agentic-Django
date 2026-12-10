# Contributing

- Set up the stack as [docs/development.md](docs/development.md) describes, with or without Docker.
- Follow the conventions in [AGENTS.md](AGENTS.md); each section links to the document that explains it.
- Before you push, `scripts/check.sh` must pass: lint, type checks, the repository checks, and the test suite with its coverage floor ([docs/development.md#checks](docs/development.md#checks)). `pre-commit run --all-files` runs the hooks CI runs.
- Fix the cause of a failure. Do not add `noqa`, type-checker ignores, `skip`, `xfail` or `--deselect`: `scripts/checks/suppressions.py` counts them against `scripts/checks/suppressions-allowed.txt`.
- Commits follow Conventional Commits in English, in the imperative mood (`feat:`, `fix:`, `test:`, `docs:`, `refactor:`, `chore:`, `ci:`).
- Report a vulnerability privately, as [SECURITY.md](SECURITY.md) says, never in a public issue.
