# Supply chain

What goes into the production image, how it is pinned, and how a deployer checks an image before running it. The CI jobs themselves are in [ci.md](ci.md); the image build in [deploy.md#image](deploy.md#image).

## What the template guarantees

| Input | How it is pinned | Updated by |
| --- | --- | --- |
| Python packages | `uv.lock` with hashes; every install is `uv sync --locked` (CI and both Dockerfiles), so a lock that disagrees with `pyproject.toml` fails | Dependabot (`uv`) |
| Base image, uv image, Postgres, Valkey, Mailpit, nginx, ZAP | tag and `@sha256:` digest, the same in every file (`pins_agree`) | Dependabot (`docker`, `docker-compose`); uv by hand ([ci.md#tool-pins](ci.md#tool-pins)) |
| GitHub Actions | full commit SHA with the version as a comment ([GitHub: secure use](https://docs.github.com/en/actions/reference/security/secure-use)) | Dependabot (`github-actions`) |
| gitleaks, oasdiff | version and SHA-256 checksum | by hand ([ci.md#tool-pins](ci.md#tool-pins)) |

Dependabot waits seven days after a release before proposing it (`cooldown`), except for security updates ([ci.md#dependabot](ci.md#dependabot)). Known vulnerabilities are caught twice: `pip-audit` on the locked packages ([ci.md#audit](ci.md#audit)) and Trivy on the built image ([ci.md#docker-smoke](ci.md#docker-smoke)).

Not pinned beyond their version: the tools CI runs with `uvx` (pre-commit) and `npx` (the Bruno CLI) resolve their own dependencies when the job starts. Those jobs hold a read-only token and no secrets. pip-audit is locked with the packages it audits: it is the `audit` group of `uv.lock` ([ci.md#audit](ci.md#audit)).

### Licenses

The template is MIT. Every package production installs (`uv sync --no-dev --all-extras`) is under a permissive license (MIT, BSD-2-Clause, BSD-3-Clause, Apache-2.0, PSF-2.0) except three, all compatible with shipping an MIT project that uses them unmodified:

- `psycopg` and `psycopg-c`: LGPL-3.0-only. The image installs them as separate, replaceable packages; a project that changes their source must publish those changes under the LGPL.
- `certifi` and part of `fido2`: MPL-2.0, which applies per file: only changes to those files must stay open.
- `qrcode`: its metadata says "Other/Proprietary License", but the license file it ships is BSD-3-Clause.

`License-Expression` or the classifiers in each installed package's `METADATA` say which license applies; re-check them when a new production dependency comes in.

### Pins

The lint job's pre-commit step runs [zizmor](https://docs.zizmor.sh/) on every workflow and composite action (its offline audits: unpinned actions, template injection, credential persistence, cache poisoning, excessive permissions and more), and two repository checks keep the workflows this way ([development.md#repository-checks](development.md#repository-checks)):

- `action_pins` fails on a `uses:` that is not an action of this repository named with GitHub's self-repository syntax (`$/...`), an action at a 40-character commit SHA, or a `docker://` image at a digest. A tag can be moved to other code by whoever controls the action's repository; a commit cannot. `$/` resolves to the commit that is running, while a workspace path (`./...`) runs whatever the job's files hold at that step ([GitHub changelog, 2026-07-30](https://blog.github.com/changelog/2026-07-30-reference-same-repository-actions-with-self-repository-syntax/); it needs runner 2.336.0 or newer on a self-hosted runner).
- `workflow_permissions` fails when a workflow has no top-level `permissions:` or grants write there, when a job grants any write scope in a workflow that `pull_request`, `pull_request_target` or `workflow_run` triggers, and when a job with `id-token: write` builds from the shared `type=gha` layer cache.

## SBOMs

Every CI run keeps two [CycloneDX](https://cyclonedx.org/specification/overview/) SBOMs as artifacts for 30 days:

| Artifact | Job | What it lists | Made by |
| --- | --- | --- | --- |
| `sbom-python-deps` | `audit` in `audit.yml` | the packages production installs from `uv.lock` (`--no-dev --all-extras`), with their hashes and PyPI URLs | `uv export --format cyclonedx1.5` ([uv: exporting a lockfile](https://docs.astral.sh/uv/concepts/projects/export/)) |
| `sbom-image` | `docker` in `ci.yml` | the Debian and Python packages in the image that job built and scanned | Trivy, `--format cyclonedx` ([Trivy: SBOM](https://trivy.dev/latest/docs/supply-chain/sbom/)) |

```bash
gh run download <run-id> --name sbom-image
```

uv marks its CycloneDX export as preview, so its fields may change between uv releases. A published image carries its own SBOM, in SPDX, inside the image index ([Verifying an image](#verifying-an-image)).

The image SBOM adds two steps to the `docker` job: Trivy reuses the layers its scan just analysed, a few seconds in all, and the job is not the slowest one of the run. The dependency SBOM runs in `audit`, a separate workflow.

## Publishing

The template deploys by building the image on the host ([deploy.md#start](deploy.md#start)), and pushes no image anywhere. [`.github/workflows/publish.yml`](../.github/workflows/publish.yml) is an opt-in for a project that wants to build once and pull a verified image instead:

1. Set the repository variable `PUBLISH_IMAGE` to `true` (Settings > Secrets and variables > Actions > Variables). Without it the workflow's only job is skipped. `DOCKER_PROD_UV_EXTRAS` (for example `s3`) becomes the image's `UV_EXTRAS`, as in [files.md](files.md#s3-compatible-storage-optional).
2. Push a version tag: `git tag v1.2.0 && git push origin v1.2.0`.

The job then:

- builds the image from the tagged commit with no GitHub Actions cache, so nothing a pull request run wrote into the shared cache reaches what is signed ([zizmor: cache poisoning](https://docs.zizmor.sh/audits/#cache-poisoning));
- scans it with Trivy, the same gate as CI, before anything is pushed;
- pushes it to `ghcr.io/<owner>/<repo>:<tag>` with `GITHUB_TOKEN` ([GitHub Container Registry](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)), from the same builder, so every layer is the one scanned. BuildKit adds an SPDX SBOM (`sbom: true`) and SLSA provenance with every build argument and source (`provenance: mode=max`) to the image index ([Docker: attestations in GitHub Actions](https://docs.docker.com/build/ci/github-actions/attestations/), [docker/build-push-action](https://github.com/docker/build-push-action));
- signs the index digest with cosign keyless signing: the certificate is issued for the job's GitHub OIDC identity, and nothing long-lived is stored ([Sigstore: signing containers](https://docs.sigstore.dev/cosign/signing/signing_with_containers/), [GitHub: OpenID Connect](https://docs.github.com/en/actions/concepts/security/openid-connect)). The index lists the SBOM and provenance manifests by digest, so the signature covers them too;
- creates a signed SLSA build provenance attestation with [actions/attest](https://github.com/actions/attest), stored with the repository and pushed next to the image;
- runs the two verification commands below against what it pushed.

Only this job holds `packages: write`, `id-token: write` and `attestations: write`; the workflow's default is no permission at all, and no pull request triggers it. An image is published only for a tag, so protect `v*` tags with a ruleset that limits who can create them ([GitHub: rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets)). A new GHCR package is private; make it public, or log the host in to `ghcr.io`, before pulling.

GitHub's attestations meet [SLSA v1.0 Build Level 2](https://slsa.dev/spec/v1.0/levels): the provenance is generated and signed by a hosted build platform ([GitHub: artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations)). Level 3 also needs the build isolated from the workflow that calls it, which GitHub reaches with a shared reusable workflow; the template does not ship one. Attestations from a private repository use GitHub's own Sigstore instance and need GitHub Enterprise Cloud.

The image is built for `linux/amd64`, as in CI.

## Verifying an image

Verify by digest: a tag can be moved, and a moved tag no longer matches the signature. With `IMAGE=ghcr.io/<owner>/<repo>@sha256:<digest>` (the digest is in the workflow run's summary, or `docker buildx imagetools inspect ghcr.io/<owner>/<repo>:<tag>`):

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

`cosign verify` fails when the image is unsigned, signed by another workflow, repository or ref, or when the digest is not the one signed ([Sigstore: verifying](https://docs.sigstore.dev/cosign/verifying/verify/), [gh attestation verify](https://cli.github.com/manual/gh_attestation_verify)). The provenance lists the base and uv images by digest and the build arguments; build arguments are therefore never secrets ([Docker: provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/)).

To run a verified image with the production Compose file, give it the name Compose expects and skip the build ([ci.md#compose-smoke](ci.md#compose-smoke) runs the stack the same way):

```bash
docker pull "$IMAGE"
docker tag "$IMAGE" project-name-prod-django   # ${PROJECT_NAME}-prod-django
docker compose -f docker/prod/compose.yaml up -d --no-build
```

The published image has `USER_UID` and `USER_GID` 1000 ([deploy.md#start](deploy.md#start)).

### Checking it locally

The same build, attestations and signature against a throwaway registry, with a throwaway key instead of keyless signing (which needs the GitHub OIDC token):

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

Remove the registry, the builder and the key pair afterwards. zizmor checks the workflows in CI ([Pins](#pins)). actionlint is not used: its last release (1.7.12, March 2026) rejects `$/` ([rhysd/actionlint#711](https://github.com/rhysd/actionlint/issues/711)).

## References

- [SLSA v1.0 levels](https://slsa.dev/spec/v1.0/levels), superseded by [v1.1](https://slsa.dev/spec/v1.1/levels) with the same Build track.
- [Docker build attestations](https://docs.docker.com/build/metadata/attestations/), [SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/).
- [Using artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations), [actions/attest-build-provenance](https://github.com/actions/attest-build-provenance) (since v4 a wrapper of `actions/attest`).
- [Sigstore keyless signing](https://docs.sigstore.dev/cosign/signing/overview/).
- [CycloneDX](https://cyclonedx.org/specification/overview/), [SPDX](https://spdx.dev/use/specifications/).
