# Supply chain

What goes into the production image, how it is pinned, and how a deployer checks an image before running it. The CI jobs themselves are in [ci.md](ci.md); the image build in [deploy.md#image](deploy.md#image).

## What the template guarantees

| Input | How it is pinned | Updated by |
| --- | --- | --- |
| Python packages | `uv.lock` with hashes; every install is `uv sync --locked` (CI and both Dockerfiles), so a lock that disagrees with `pyproject.toml` fails | Dependabot (`uv`) |
| Base image, uv image, Postgres, Valkey, Mailpit | tag and `@sha256:` digest | Dependabot (`docker`, `docker-compose`); uv by hand ([ci.md#tool-pins](ci.md#tool-pins)) |
| GitHub Actions | full commit SHA with the version as a comment ([GitHub: secure use](https://docs.github.com/en/actions/reference/security/secure-use)) | Dependabot (`github-actions`) |
| gitleaks, oasdiff | version and SHA-256 checksum | by hand ([ci.md#tool-pins](ci.md#tool-pins)) |

Dependabot waits seven days after a release before proposing it (`cooldown`), except for security updates ([ci.md#dependabot](ci.md#dependabot)). Known vulnerabilities are caught twice: `pip-audit` on the locked packages ([ci.md#audit](ci.md#audit)) and Trivy on the built image ([ci.md#docker-smoke](ci.md#docker-smoke)).

Not pinned beyond their version: the tools CI runs with `uvx` (pre-commit, pip-audit) and `npx` (the Bruno CLI) resolve their own dependencies when the job starts. Those jobs hold a read-only token and no secrets.

## SBOMs

Every CI run keeps two [CycloneDX](https://cyclonedx.org/specification/overview/) SBOMs as artifacts for 30 days:

| Artifact | Job | What it lists | Made by |
| --- | --- | --- | --- |
| `sbom-python-deps` | `audit` in `audit.yml` | the packages production installs from `uv.lock` (`--no-dev --all-extras`), with their hashes and PyPI URLs | `uv export --format cyclonedx1.5` ([uv: exporting a lockfile](https://docs.astral.sh/uv/concepts/projects/export/)) |
| `sbom-image` | `docker` in `ci.yml` | the Debian and Python packages in the image that job built and scanned | Trivy, `--format cyclonedx` ([Trivy: SBOM](https://trivy.dev/latest/docs/supply-chain/sbom/)) |

```bash
gh run download <run-id> --name sbom-image
```

uv marks its CycloneDX export as preview, so its fields may change between uv releases.

The image SBOM adds two steps to the `docker` job: Trivy reuses the layers its scan just analysed, a few seconds in all, and the job is not the slowest one of the run. The dependency SBOM runs in `audit`, a separate workflow.

## References

- [SLSA v1.0 levels](https://slsa.dev/spec/v1.0/levels), superseded by [v1.1](https://slsa.dev/spec/v1.1/levels) with the same Build track.
- [Docker build attestations](https://docs.docker.com/build/metadata/attestations/), [SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/).
- [Using artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations), [actions/attest-build-provenance](https://github.com/actions/attest-build-provenance) (since v4 a wrapper of `actions/attest`).
- [Sigstore keyless signing](https://docs.sigstore.dev/cosign/signing/overview/).
- [CycloneDX](https://cyclonedx.org/specification/overview/), [SPDX](https://spdx.dev/use/specifications/).
