# 11 — CI lint without Galaxy

## What

| File | Purpose |
|---|---|
| `.github/workflows/test.yml` | job `ansible-lint`: installs `theforeman.foreman` 6.0.0 from its GitHub release tarball, then runs `ansible-lint --offline` |

## Why

Galaxy answered 503 on every path from 2026-12-26 16:27 UTC. ansible-lint
installs the dependencies named in `galaxy.yml` before it lints, from Galaxy,
so the job failed on the outage and not on the code (PR #8, 2026-12-28). The
other jobs do not need the dependency and were green.

`theforeman.foreman` publishes the same tarball it uploads to Galaxy as a
GitHub release asset. 6.0.0 is the lowest version `galaxy.yml` accepts, so a
lint pass proves the code against the floor of the range. `--offline` stops
ansible-lint from trying Galaxy anyway; the dependency is already on the
collections path.

## Why not

- **Wait for Galaxy.** An outage of someone else's service would keep every PR
  red for its whole length.
- **Install from the git repository.** A checkout of `foreman-ansible-modules`
  lacks the vendored `plugins/module_utils/_apypie.py`, which `make vendor`
  adds only at release.
- **Drop the dependency from the lint.** Without it, ansible-lint cannot
  resolve the `theforeman.foreman.*` modules the role calls, and the
  production profile fails on them.

The release workflow still publishes to Galaxy and cannot do without it.
