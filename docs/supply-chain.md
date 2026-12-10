# Supply chain

What goes into the production image, how it is pinned, and how to verify a published image. CI jobs: [ci.md](ci.md); image build: [deploy.md#image](deploy.md#image).

## What the template guarantees

| Input | How it is pinned | Updated by |
| --- | --- | --- |
| Python packages | `uv.lock` with hashes; every install is `uv sync --locked` (CI and both Dockerfiles), so a lock that disagrees with `pyproject.toml` fails | Dependabot (`uv`) |
| Base image, uv image, Postgres, Valkey, Mailpit, nginx, ZAP | tag and `@sha256:` digest, the same in every file (`pins_agree`) | Dependabot (`docker`, `docker-compose`); uv by hand ([ci.md#tool-pins](ci.md#tool-pins)) |
| GitHub Actions | full commit SHA with the version as a comment ([GitHub: secure use](https://docs.github.com/en/actions/reference/security/secure-use)) | Dependabot (`github-actions`) |
| gitleaks, oasdiff | version and SHA-256 checksum | by hand ([ci.md#tool-pins](ci.md#tool-pins)) |

- Dependabot waits 7 days except for security updates ([ci.md#dependabot](ci.md#dependabot)). Vulnerabilities are caught by `pip-audit` on the lock ([ci.md#audit](ci.md#audit)) and Trivy on the image ([ci.md#docker-smoke](ci.md#docker-smoke)).
- Not pinned beyond their version: `uvx pre-commit` and `npx` Bruno CLI in CI (read-only token, no secrets).

### Licenses

MIT template. Production packages are permissive except, all fine for an MIT project using them unmodified:

- `psycopg`, `psycopg-c`: LGPL-3.0-only (installed as replaceable packages; publish changes to their source).
- `certifi`, part of `fido2`: MPL-2.0 (per file).
- `qrcode`: metadata says proprietary, the shipped license file is BSD-3-Clause.

Re-check `License-Expression`/classifiers when adding a production dependency.

### Pins

[zizmor](https://docs.zizmor.sh/) runs in pre-commit on every workflow and composite action. Repository checks ([development.md#repository-checks](development.md#repository-checks)):

- `action_pins`: `uses:` must be a 40-character SHA, a `docker://` digest, or this repository's own action via `$/...` ([self-repository syntax](https://blog.github.com/changelog/2026-07-30-reference-same-repository-actions-with-self-repository-syntax/); self-hosted runners need a recent runner), never a tag or `./...`.
- `workflow_permissions`: top-level `permissions:` present and read-only; no write scopes in `pull_request`/`pull_request_target`/`workflow_run` workflows; no `id-token: write` job building from the shared `type=gha` cache.
- actionlint is not used while it rejects `$/` ([rhysd/actionlint#711](https://github.com/rhysd/actionlint/issues/711)); reconsider once that is fixed.

## SBOMs

Every CI run keeps two [CycloneDX](https://cyclonedx.org/specification/overview/) SBOMs for 30 days:

| Artifact | Job | What it lists | Made by |
| --- | --- | --- | --- |
| `sbom-python-deps` | `audit` in `audit.yml` | the packages production installs from `uv.lock` (`--no-dev --all-extras`), with their hashes and PyPI URLs | `uv export --format cyclonedx1.5` ([uv: exporting a lockfile](https://docs.astral.sh/uv/concepts/projects/export/)) |
| `sbom-image` | `docker` in `ci.yml` | the Debian and Python packages in the image that job built and scanned | Trivy, `--format cyclonedx` ([Trivy: SBOM](https://trivy.dev/docs/latest/supply-chain/sbom/)) |

```bash
gh run download <run-id> --name sbom-image
```

uv marks its CycloneDX export as preview. A published image carries its own SPDX SBOM in the index ([Verifying an image](#verifying-an-image)).

## Publishing

The template builds on the host and pushes nothing. [`publish.yml`](../.github/workflows/publish.yml) is opt-in:

1. Set repository variable `PUBLISH_IMAGE=true` (Settings > Secrets and variables > Actions > Variables); optionally `DOCKER_PROD_UV_EXTRAS` (e.g. `s3`, [files.md](files.md#s3-compatible-storage-optional)).
2. Push a version tag: `git tag v1.2.0 && git push origin v1.2.0`.

The job builds from the tag without the Actions cache ([cache poisoning](https://docs.zizmor.sh/audits/#cache-poisoning)), gates on Trivy, pushes `ghcr.io/<owner>/<repo>:<tag>` with an SPDX SBOM and `provenance: mode=max` ([Docker attestations](https://docs.docker.com/build/ci/github-actions/attestations/)), signs the index digest with cosign keyless ([Sigstore](https://docs.sigstore.dev/cosign/signing/signing_with_containers/)), adds an [actions/attest](https://github.com/actions/attest) provenance attestation, and runs the verification below.

- Only that job holds `packages: write`, `id-token: write`, `attestations: write`; no pull request triggers it.
- Protect `v*` tags with a ruleset. A new GHCR package is private: make it public or log the host in.
- [SLSA Build L2](https://slsa.dev/spec/v1.0/levels); L3 would need an isolated reusable workflow (not shipped). Private-repo attestations need GitHub Enterprise Cloud. `linux/amd64` only.

## Verifying an image

Always by digest (`IMAGE=ghcr.io/<owner>/<repo>@sha256:<digest>`, from the run summary or `docker buildx imagetools inspect`):

```bash
# The signature: made by publish.yml of this repository, on a v* tag.
cosign verify "$IMAGE" \
  --certificate-identity-regexp '^https://github\.com/<owner>/<repo>/\.github/workflows/publish\.yml@refs/tags/v' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com

# The SLSA provenance attestation, with the GitHub CLI.
gh attestation verify "oci://$IMAGE" --repo <owner>/<repo> \
  --signer-workflow <owner>/<repo>/.github/workflows/publish.yml

# The SBOM and the provenance BuildKit attached.
docker buildx imagetools inspect "$IMAGE" --format '{{ json .SBOM }}' > sbom.spdx.json
docker buildx imagetools inspect "$IMAGE" --format '{{ json .Provenance }}' > provenance.json
```

`cosign verify` fails for unsigned images or a different workflow, repository, ref or digest ([Sigstore: verifying](https://docs.sigstore.dev/cosign/verifying/verify/), [gh attestation verify](https://cli.github.com/manual/gh_attestation_verify)). Provenance records build arguments, so they are never secrets.

Run it with the production Compose file under the name Compose expects ([ci.md#compose-smoke](ci.md#compose-smoke) does the same); the image has UID/GID 1000:

```bash
docker pull "$IMAGE"
docker tag "$IMAGE" project-name-prod-django   # ${PROJECT_NAME}-prod-django
docker compose -f docker/prod/compose.yaml up -d --no-build
```

### Checking it locally

Same build, attestations and signature against a throwaway registry and key:

```bash
docker run -d --name local-registry -p 127.0.0.1:5000:5000 registry:3
docker buildx create --name attest --driver docker-container --driver-opt network=host
docker buildx build --builder attest -f docker/prod/Dockerfile \
  --sbom=true --provenance=mode=max --push -t localhost:5000/project:test --metadata-file build.json .
docker buildx imagetools inspect localhost:5000/project:test   # the image and its attestation manifest
IMAGE=localhost:5000/project@$(jq -r '."containerimage.digest"' build.json)
cosign generate-key-pair
cosign signing-config create --out offline.json   # no transparency log for a local test
cosign sign --yes --key cosign.key --signing-config offline.json "$IMAGE"
cosign verify --key cosign.pub --insecure-ignore-tlog=true "$IMAGE"
```

Remove the registry, builder and key pair afterwards.
