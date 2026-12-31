---
doc_type: guide
status: normative
version: 1.3.0
verified: 2026-12-30
---

<!-- DOC-BRAND -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../docs/assets/brand/arqux-logo-primary-dark.svg">
    <img alt="ArqUX" src="../../../docs/assets/brand/arqux-logo-primary-light.svg" width="240">
  </picture>
</p>
<p align="center"><sub>Guide · Normative · ArqUX 1.3.0</sub></p>
<!-- /DOC-BRAND -->

# CI/CD pattern on GitHub Actions: per-OS smokes and publish with fan-in

*English translation — canonical source: `docs/es/guias/github-actions-release.md`*

Normative guide for ArqUX's CI pattern, per-OS smoke pipeline and PyPI publication. The contract is fixed in YAML and enforced by `tests/test_ci_workflow_pattern.py`.

## Contract guarantee

1. Per-OS smokes are **separate, parallel jobs**: Linux, Windows and macOS run in the same workflow run, each with its Python 3.10–3.12 matrix and `fail-fast: false`.
2. The **full Linux suite** is also a reusable workflow and runs in parallel with the smokes.
3. The artifact **build** runs in parallel with validation and uploads an immutable artifact (`release-dist`) containing `dist/` and `release-assets/SHA256SUMS.txt`.
4. **PyPI publication** is one `publish` job with `needs: [test, smoke-linux, smoke-windows, smoke-macos, build]`. GitHub does not start it if any dependency fails, is cancelled or is skipped. `publish` is the only job with `id-token: write` and `attestations: write`.
5. After publish, `verify-published` (Ubuntu/Windows/macOS matrix) checks `arqux==VERSION` installs from PyPI and initializes a workspace; `github-release` creates the GitHub Release with the same assets and `contents: write`.
6. `quickstart.yml` validates the published package's user path, but **it is not a publication gate**.

## Workflow map

| File | Kind | Trigger | Role |
|---|---|---|---|
| `.github/workflows/smoke.yml` | reusable (`workflow_call`) | called by `ci.yml` and `release.yml` | one OS smoke: checkout, uv, Python matrix, dependencies, POSIX/Windows import smoke, `arqux init` + AGENTS.md hash + `DOM:arqux`, `check_surfaces.py`, portability suite (11 files) |
| `.github/workflows/test.yml` | reusable (`workflow_call`) | called by `ci.yml` and `release.yml` | full Linux suite (Python 3.10–3.12 matrix), ruff, warn-only mypy, conformance-columns fetch, pytest with coverage and the five governance gates with `if: always()` |
| `.github/workflows/ci.yml` | PR/branch orchestrator | `push`/`pull_request` to `master`/`main`, `workflow_dispatch` | parallel fan-out: `test`, `smoke-linux`, `smoke-windows`, `smoke-macos`; `upgrade-check` and `dep-scan` with `needs: test`; `lint` |
| `.github/workflows/release.yml` | tag orchestrator | push of `v*.*.*` tags | parallel fan-out: `test`, `smoke-linux`, `smoke-windows`, `smoke-macos`, `build`; fan-in: `publish` needs all five; then `github-release` and `verify-published` with `needs: publish` |
| `.github/workflows/quickstart.yml` | user-path validation | push/PR/tag/manual | installs the published package from PyPI and validates `arqux init`; **does not block the release** |

`macos.yml` was retired: its smoke now lives in `smoke.yml` and enters the gate like every other OS.

## Flow

```text
push / PR ──▶ ci.yml ──┬─▶ test.yml (full Linux, matrix 3.10–3.12)
                       ├─▶ smoke.yml (Linux  · matrix)
                       ├─▶ smoke.yml (Windows · matrix)
                       ├─▶ smoke.yml (macOS-15-intel · matrix)
                       └─▶ upgrade-check · dep-scan (needs: test) · lint

tag v*.*.* ─▶ release.yml ─┬─▶ test.yml      ┐
                           ├─▶ smoke.yml × 3 ├─▶ publish (needs: all)
                           └─▶ build           ┘      │
                                                      ├─▶ verify-published (PyPI, 3 OS)
                                                      └─▶ github-release (assets + notes)
```

## Why reusable workflows

- **Single source of truth:** per-OS instructions live once in `smoke.yml`; `ci.yml` and `release.yml` invoke it with `with: os:` instead of duplicating steps.
- **Native parallelism:** jobs in a workflow run concurrently unless they declare `needs`; the three smokes, `test` and `build` start together.
- **Native, auditable fan-in:** `publish.needs` is the publication contract. There is no API polling or waiting on another workflow's run (the old `preflight` queried `ci.yml` through `gh api`, could time out after 15 minutes and did not cover macOS).
- **Discarded alternative (separate per-OS workflow files with polling):** one independent workflow per OS requires querying conclusions by API for the SHA, suffers races when a tag push has not started a run yet and duplicates logic. GitHub recommends reusable workflows for this composition.

## Fan-in contract

- `publish.needs: [test, smoke-linux, smoke-windows, smoke-macos, build]`.
- No `if: always()` or `continue-on-error` in the chain: a failure, cancellation or skip of any dependency leaves `publish` as `skipped`.
- `verify-published` and `github-release` use `needs: publish`: they do not run without a successful publication.
- The tag is the source of the SHA: all jobs run **fresh** on the tagged commit, not on an older branch run.

## Least-privilege permissions

| Job | Permissions | Why |
|---|---|---|
| Workflow level | `contents: read` | repo checkout and reading |
| `build` | `contents: read` | build and verify the wheel; **no** `id-token` |
| `publish` | `id-token: write`, `attestations: write`, `contents: read` | PyPI Trusted Publishing OIDC + Sigstore attestations |
| `github-release` | `contents: write` | create the GitHub Release with assets |
| `verify-published` | inherits `contents: read` | install and verify only |

The pattern stores **no PyPI secrets**: publication uses OIDC Trusted Publishing and the repository **already has** the PyPI publisher configured for the `release.yml` workflow. **Compatibility invariant:** the Trusted Publisher is bound to the workflow filename (`release.yml`) and, if present, to the environment; therefore the pattern keeps `.github/workflows/release.yml`, the `v*.*.*` tag trigger and no new `environment` (the previous workflow did not use one either). Renaming the workflow or adding a `pypi` environment requires updating the publisher configuration on PyPI/GitHub first.

## Build → publish integrity

1. `build` verifies `GITHUB_REF_NAME#v == pyproject.toml [project].version`.
2. Builds `sdist` + `wheel`, runs `twine check`, re-scans the `sdist` with `scripts/secret_scan.py`, writes `release-assets/SHA256SUMS.txt` and verifies the wheel in a clean venv (including `UI_VERSION == meta['ui_version']` and `arqux.__version__ == meta['framework_version']` assertions).
3. Uploads `release-dist` with `dist/` and `release-assets/`.
4. `publish` downloads exactly that artifact, checks `sha256sum -c ../release-assets/SHA256SUMS.txt` and publishes with `pypa/gh-action-pypi-publish@v1.14.3` (pinned action tag), which generates Sigstore attestations.
5. After publish, the job verifies `arqux==VERSION` installs from PyPI; `verify-published` repeats the check on Ubuntu, Windows and macOS.

## Parallelism, runners and concurrency

- `smoke.yml` and `test.yml` use `strategy.fail-fast: false`: one failing Python combination does not cancel the rest.
- macOS uses `macos-15-intel` (Intel pool) to avoid the long arm64 queue. Because macOS **is** a gate, a runner queue or cancellation blocks the release: that is the deliberate cost of "all green"; if needed, document a self-hosted pool or change the label in one place (`ci.yml`/`release.yml`).
- `release.yml` uses `concurrency: group: release-${{ github.ref }}, cancel-in-progress: false` so an in-flight publication is never killed or replaced.
- `ci.yml`/`release.yml` never use `pull_request_target`; they do not run fork code with elevated permissions.

## Recommended GitHub configuration (manual)

- **Branch protection** on `master`: require the `CI` status checks (exact UI names appear after the first run; the contract expects `test`, `smoke-linux`, `smoke-windows`, `smoke-macos`, `lint`) and require PRs.
- **Tag protection** for `v*.*.*` (or deployment-environment rules) so only maintainers publish.
- **PyPI Trusted Publishing (already configured)**: keep the `release.yml` workflow and the tag trigger; if a `pypi` environment with reviewers is associated in the future, mirror it in the `publish` job and update the publisher on PyPI.
- **Actions permissions**: the workflow declares explicit job permissions; do not grant default write-all.

## Extending the pattern

- **New OS:** add a `uses: ./.github/workflows/smoke.yml` job with `with: os: <runner>` to `ci.yml` and `release.yml`, and add its job id to `publish.needs` in `release.yml`.
- **New gate:** define the reusable workflow (or job with its own `needs`) and add it to `publish.needs` in `release.yml`; if it also applies to PRs, invoke it from `ci.yml`. Update `tests/test_ci_workflow_pattern.py`.

## Troubleshooting

| Symptom | Cause | Action |
|---|---|---|
| `publish` is `skipped` | a `needs` job failed, was cancelled or skipped | inspect the red job; fix and re-tag |
| `smoke-macos` stays queued | macOS pool capacity | wait or change label/self-hosted; do not drop it from the gate without a decision |
| OIDC error in `publish` | PyPI Trusted Publisher does not match workflow/environment (`release.yml`, no environment) | verify the workflow was not renamed and no environment was added without updating PyPI/GitHub settings |
| `sha256sum -c` fails in `publish` | downloaded artifact does not match build | do not force; inspect artifact upload/download |
| Tag does not match version | `pyproject.toml` ≠ tag | fix version before publishing |
| `quickstart` red on tag | validates published package, does not block release | treat as post-publish verification |

## See also

- [Contributing to ArqUX](../../../docs/en/root/CONTRIBUTING.md) — setup, tests and PR flow
- [Deploying ArqUX](despliegue.md) — deployment modes and operation
- [`.github/workflows/smoke.yml`](../../../.github/workflows/smoke.yml) · [`.github/workflows/test.yml`](../../../.github/workflows/test.yml) · [`.github/workflows/ci.yml`](../../../.github/workflows/ci.yml) · [`.github/workflows/release.yml`](../../../.github/workflows/release.yml)

<!-- DOC-FOOT -->
<hr>
<p align="center"><sub>ArqUX 1.3.0 · verified 2026-12-30 · <a href="../../../docs/en/README.md">documentation index</a></sub></p>
<!-- /DOC-FOOT -->
