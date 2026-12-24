# 09 — `mirror_content_view`: copy a published view into another Katello

## What

| File | Purpose |
|---|---|
| `plugins/module_utils/publication.py` | `PublishedContentView` and its parts (`PublishedRepository`, `GpgKey`, `ActivationKeyProfile`, `ContentOverride`): a view as hosts in one environment receive it |
| `plugins/modules/published_content_view_info.py` | read-only module over `PublishedContentView` |
| `plugins/module_utils/mirror_plan.py` | `MirrorPlan`: from that description to `theforeman.foreman` module arguments; `rpm_count_mismatches` |
| `plugins/filter/mirror.py`, `mirror_plan.yml`, `rpm_count_mismatches.yml` | the two filters and their documentation |
| `roles/mirror_content_view/` | the role: every call to the target, theforeman.foreman for objects, `repository_sync` for syncs |
| `plugins/module_utils/content_view.py` | `LifecycleEnvironment` and `ContentView` gain a `label` (default `''`, so existing callers are unchanged) |
| `galaxy.yml` | dependency `theforeman.foreman: '>=6.0.0,<7.0.0'` |
| `meta/runtime.yml` | `published_content_view_info` in the action group `katello` |
| `tests/unit/fake_publication.py`, two test files | the module and the plan against an in-memory published view |

## Why

An isolated Katello (its own security domain) has to serve its hosts exactly
what the main Katello serves the rest of the fleet, without those hosts ever
talking to the main one. The copy is built in the isolated organization and
fed from the main server's publications; only the isolated Katello reaches the
main one, anonymously, for open publications.

## How

- **Two servers, two connections.** The source is read by
  `published_content_view_info` with options given in the play; the role is
  handed the result as data and talks only to the target (environment or
  `module_defaults` for both action groups). A token of one never reaches the
  other.
- **Feed = the source's publication** (`full_path` of the environment's copy),
  `mirror_content_only`: the copy follows what the source environment serves
  (its frozen version), not what the source's upstream holds today. A
  protected publication (`unprotected: false`, needs a client certificate)
  falls back to the source repository's upstream `url`.
- **Labels as on the source** for products, repositories, the view and the
  environment, so content labels on hosts (`<org>_<product>_<repo>`) match the
  source's whenever the organization labels match; overrides are rewritten to
  the target organization's label anyway.
- **Publish only when needed.** `content_view_version` without a version
  publishes every time. The role publishes when the target view reports
  `needs_publish` not false (true: never published or Library changed; null:
  Katello cannot tell), and refuses a server that does not report it.
  Promotion uses `current_lifecycle_environment: Library`, idempotent.
- **Activation keys** register to `<environment label>/<view label>`
  (`content_view_environments`, multi-CV era); overrides of content outside the
  view take no effect on a host, so they are reported (`ignored_overrides`),
  not copied. A key that registers hosts anywhere else is refused.
- **Latest-only copy** (`retain_package_versions` N > 0): Katello's
  `retain_package_versions_count`, i.e. Pulp's `retain_package_versions`. Pulp
  puts the older non-modular versions on the skip list while it parses
  `primary.xml`, so they are never downloaded, and removes them from each new
  repository version; modular packages are exempt (a module stream may pin a
  version that is not the newest). Katello and Pulp both refuse it unless the
  mirroring policy is `additive`, so the plan switches the policy with it.
  For a typical EL8 view this cuts the copy from about 245 GiB to about 51 GiB.
- **Excluded repositories** (`Product/Repository`): taken out of the source
  description before planning, with their overrides and their now unused GPG
  keys; a name the source does not hold is refused, so a typo cannot pass as
  "nothing excluded".
- **Verification**: the copy is read back with the same module and compared
  repository by repository on RPM counts (upstream-fed and excluded
  repositories skipped). A latest-only copy can only be checked for holding
  some RPMs and no more than the source: the expected latest count would need
  the source's `primary.xml`, which the target side may not be able to fetch.
- **Computation in Python, not Jinja.** ansible-core 2.19 stopped turning a
  string that looks like a list back into a list, so Jinja loops that build
  argument lists are out; `MirrorPlan` builds them and is unit-tested.

## Rejected alternatives

- **Own modules for the eight object types** (GPG key, product, repository,
  environment, view, version, host collection, activation key): a rewrite of
  `theforeman.foreman`, which is maintained, recorded-tested against real
  servers and carries 24 patches for Katello API quirks. Its weak points (a
  2000-line helper, a 240-line `activation_key` main) do not touch us.
- **Read the source inside the role**: the role would need two sets of
  connection variables, and a token would travel through role vars.
- **Katello Inter-Server Sync (network)**: built for Red Hat content and
  upstream credentials; this needs custom repositories fed anonymously.
- **Publish on every run** or **on "sync changed"**: the first breaks
  idempotency, the second misses a publish that failed after a changing sync.
- **Latest-only by filtering the source view** (a filtered content view on the
  source, or package filters in the copy's view): the copy's repositories
  would still download every version; only the repository retention count
  keeps the old versions off the target's disk.
- **`on_demand` instead of latest-only**: the target would fetch packages from
  the source when its hosts first ask, so hosts would depend on the
  source being reachable at install time.

## Verification

Unit tests (63, 19 new), ansible-test sanity, ansible-lint (production),
ansible-doc for the module, both filters and both roles, on
`rockylinux:10.3.20261112.0-ansible` (ansible-core 2.21.7).

Real run, 2026-12-24: an EL8 view of 15 repositories (version 12.0 in a
non-Library environment, one activation key with 15 overrides), copied into an
empty organization of a Foreman 3.19 / Katello target, latest-only
(`retain_package_versions: 1`) with one repository excluded. First run: 24
minutes, `changed=10`, 14 repositories synced (AppStream parsed 9942
packages, the count estimated beforehand from `primary.xml`), version 1.0
published and promoted, the RPM count check passed. Second run: `changed=0`,
publish skipped on `needs_publish: false`.
