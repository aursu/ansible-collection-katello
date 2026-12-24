# 08 — Release by tag: pre-flight, tests, Galaxy, GitHub release

## What

| File | Purpose |
|---|---|
| `.github/workflows/release.yml` | on a tag `v*`: pre-flight, unit tests, build, publish to Galaxy, GitHub release with the tarball |
| `.github/scripts/release_preflight.py` | the tag must match `galaxy.yml`'s version, the version must be semver and not yet on Galaxy; runnable by hand before tagging |
| `tests/unit/scripts/test_release_preflight.py` | its tests (14) |

The script and its tests are copied from `aursu.baseprofile` unchanged; the
script holds nothing collection-specific, and the test fixtures only had the
collection name replaced.

## Why

Galaxy takes the version from `galaxy.yml`, ignores the tag, and refuses a
version it already holds. A tag that does not match publishes the wrong
version under the right name, and a published version cannot be replaced:
the tag can only be abandoned. Both are cheap to catch before the build and
impossible to repair after the upload.

## How a release is made

1. A pull request moves `CHANGELOG.md`'s `[Unreleased]` entries under the new
   version and sets `version:` in `galaxy.yml`. Merged by the owner.
2. On the merged `main`, by hand: `python .github/scripts/release_preflight.py --tag vX.Y.Z`.
3. An annotated tag `vX.Y.Z` on that commit, pushed. The workflow does the rest.

`GALAXY_API_KEY` is a repository secret; the publish step refuses to run
without it and passes it with `--api-key` (the token file alone gives 401).

## Rejected alternatives

- **Publish from `main` on every merge**: every merge would need a version
  bump, and a release would no longer be a deliberate act.
- **Read the version from the tag and rewrite `galaxy.yml` in CI**: the
  repository would then hold a version that differs from what was published.
- **A shared reusable workflow across the aursu collections**: one more
  repository to version; two copies of a stable script cost less for now.

## Verification

2026-12-24 on the build server: 37 unit tests pass (23 collection, 14
pre-flight); the script on this collection with `--tag v0.1.0` → "safe to
publish" (Galaxy does not hold `aursu.katello` 0.1.0), with `--tag v0.2.0` →
refused, exit 1; sanity and ansible-lint clean.

A first sanity run failed in `compile` on `._release_preflight.py`: macOS tar
packs extended attributes of a copied file as an AppleDouble `._` file. Not
in git; the test transfer now runs with `COPYFILE_DISABLE=1`.

The workflow itself runs for the first time on the first tag.
