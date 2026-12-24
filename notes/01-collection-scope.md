# 01 — Why a collection of its own, and what it does not do

## What

The skeleton of `aursu.katello`: `galaxy.yml`, `meta/runtime.yml`, README,
licence. No module yet.

## Goal

Get a freshly built package from an upstream yum repository to the hosts that
consume a content view, and nothing besides that package.

Katello offers two routes after the repository sync:

1. **Publish the content view.** The new version is a snapshot of the current
   Library state of every repository in the view. If the view holds seventeen
   repositories (OS, EPEL, Remi, vendor repositories, your own), a publish made
   for one package also ships everything the sync plans brought into the
   other sixteen since the last publish.
2. **Incremental update** (`POST /katello/api/content_view_versions/incremental_update`).
   It copies named content units into an existing version, producing a minor
   version (`83.0` → `83.1`), and promotes that version to the named
   environments. The other repositories keep their state.

This collection implements route 2.

## Why not theforeman.foreman

- It has `repository_sync` and `content_view_version` (publish, promote) but
  **no incremental update module**: checked against the module list of the
  `develop` branch (95 modules), 2026-12-23.
- It depends on `apypie` (a Python package on the controller) and reads the
  server's apidoc at runtime. Here the API is called directly with
  `ansible.module_utils.urls`: no dependency beyond ansible-core.
- Its `repository_sync` reports `changed` for every call, whether the sync
  brought anything or not. Here `changed` follows the result: a new repository
  version, or none.
- It is GPL-3.0-or-later. Its logic is read as a reference; no code is copied,
  so this collection stays MIT.

## What it does not do

- **Remove packages.** Incremental update only adds. A package deleted
  upstream leaves hosts' content only through a regular publish.
- **Create** products, repositories, content views or environments. Those are
  set up once; this collection operates on what exists and refuses when a named
  object is missing.
- **Publish or promote whole versions.** That is route 1.

## Rejected alternatives

- **Write into Pulp directly** (a new publication or distribution behind
  Katello's back): Katello's database would not know of it, the next publish
  or promote would overwrite the distribution, and smart proxies would never
  receive the content.
- **Extend theforeman.foreman with an incremental update module**: inherits
  the dependency, the runtime apidoc and the licence, and a contribution
  upstream is not under our control.
