# Supply chain

## Pins

- Python packages: `uv.lock` with hashes; every install is `uv sync --locked`.
- Images (Python, uv, Postgres, Valkey, Mailpit, nginx): tag plus `@sha256:` digest.
- GitHub Actions: full commit SHA, enforced by zizmor (`.github/zizmor.yml`) in pre-commit ([zizmor](https://docs.zizmor.sh/)).
- gitleaks and oasdiff: version plus SHA-256 checksum ([ci.md#tool-pins](ci.md#tool-pins)).
- Vulnerabilities: pip-audit on the lock ([ci.md#audit](ci.md#audit)), Trivy on the image ([ci.md#docker-smoke](ci.md#docker-smoke)).
- When you add a production dependency, check its license.

## SBOMs

Every CI run keeps two [CycloneDX](https://cyclonedx.org/) SBOMs for 30 days: `sbom-python-deps` (from `uv.lock`, job `audit`) and `sbom-image` (Trivy, job `docker`).

```bash
gh run download <run-id> --name sbom-image
```

## Publishing

Off by default. To publish a signed image to GHCR with [`publish.yml`](../.github/workflows/publish.yml):

1. Set the repository variable `PUBLISH_IMAGE=true` (and optionally `DOCKER_PROD_UV_EXTRAS`, e.g. `s3`).
2. Protect `v*` tags with a ruleset.
3. Push a tag: `git tag v1.2.0 && git push origin v1.2.0`.

The job scans with Trivy, pushes `ghcr.io/<owner>/<repo>:<tag>` with an SBOM and provenance, signs it with [cosign keyless](https://docs.sigstore.dev/cosign/signing/signing_with_containers/) and adds a [GitHub attestation](https://docs.github.com/en/actions/security-for-github-actions/using-artifact-attestations).

## Verifying an image

Always by digest:

```bash
IMAGE=ghcr.io/<owner>/<repo>@sha256:<digest>
cosign verify "$IMAGE" \
  --certificate-identity-regexp '^https://github\.com/<owner>/<repo>/\.github/workflows/publish\.yml@refs/tags/v' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
gh attestation verify "oci://$IMAGE" --repo <owner>/<repo> \
  --signer-workflow <owner>/<repo>/.github/workflows/publish.yml
```

Run it under the name Compose expects:

```bash
docker pull "$IMAGE"
docker tag "$IMAGE" project-name-prod-django   # ${PROJECT_NAME}-prod-django
docker compose -f docker/prod/compose.yaml up -d --no-build
```
