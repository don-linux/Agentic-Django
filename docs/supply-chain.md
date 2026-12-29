# Supply chain

## Pins

- Python packages: `uv.lock` with hashes; every install is `uv sync --locked`.
- Images: tag plus `@sha256:` digest, the same in every file (`core/tests/test_pins.py`).
- GitHub Actions: full commit SHA, enforced by zizmor in pre-commit ([zizmor](https://docs.zizmor.sh/)).
- Tools pinned by hand: [the list](../.agents/skills/maintain-django-template/SKILL.md#tools-pinned-by-hand).
- Vulnerabilities: pip-audit on the lock ([ci.md#audit](ci.md#audit)), Trivy on the image ([ci.md#docker](ci.md#docker)).
- When you add a production dependency, check its license.
- An SBOM on demand: `uv export --locked --no-dev --all-extras --format cyclonedx1.5`.

## Publishing

Off by default. To publish a signed image to GHCR with [`publish.yml`](../.github/workflows/publish.yml):

1. Set the repository variable `PUBLISH_IMAGE=true` (and optionally `DOCKER_PROD_UV_EXTRAS`, e.g. `s3`).
2. Protect `v*` tags with a ruleset.
3. Once CI is green on `main`, tag that commit: `git tag v1.2.0 && git push origin v1.2.0`. The job refuses any other commit.

The job scans with Trivy, pushes `ghcr.io/<owner>/<repo>:<tag>` with an SBOM and provenance, and signs it with [cosign keyless](https://docs.sigstore.dev/cosign/signing/signing_with_containers/).

A keyless signature writes the repository's name, the workflow and the commit to [Rekor](https://docs.sigstore.dev/logging/overview/), a public log that cannot be edited. In a private repository, remove the signing steps if those are secret.

## Verifying an image

Always by digest. The image's name is lowercase; the identity keeps the capitals of the repository on GitHub:

```bash
IMAGE=ghcr.io/<owner>/<repo>@sha256:<digest>
cosign verify "$IMAGE" \
  --certificate-identity-regexp '^https://github\.com/<owner>/<repo>/\.github/workflows/publish\.yml@refs/tags/v' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

Run it under the name Compose expects:

```bash
docker pull "$IMAGE"
docker tag "$IMAGE" project-name-prod-django   # ${PROJECT_NAME}-prod-django
docker compose -f docker/prod/compose.yaml up -d --no-build
```
