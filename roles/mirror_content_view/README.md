# Ansible Role: mirror_content_view

Copies a content view, as one lifecycle environment of a **source** Katello
serves it, into an organization of a **target** Katello - so that hosts
registered to the target get exactly what hosts registered to the source get.

The source is data only: the result of
`aursu.katello.published_content_view_info`, read beforehand. Every call of the
role goes to the target:

1. GPG keys the repositories name; the lifecycle environment, after Library;
2. products and repositories with the source's labels. Each repository is fed
   from the **source's publication** of it (`mirror_content_only`), so the copy
   holds what the source environment serves, not what its upstream holds today.
   A protected publication (one that needs a client certificate) falls back to
   the source repository's own upstream feed. Optionally latest-only: see
   below;
3. `aursu.katello.repository_sync` for each repository;
4. the content view with these repositories; a new version is
   published only when Katello reports `needs_publish`, then promoted;
5. host collections and activation keys, with the source's repository
   overrides (content labels rewritten to the target organization's label);
6. the copy is read back and its RPM counts compared with the source,
   repository by repository (upstream-fed repositories are skipped).

A second run changes nothing unless the source changed. What to build is
computed by the filter `aursu.katello.mirror_plan`; it refuses repositories
that are not yum, and protected ones with no upstream feed.

## Latest-only copy, excluded repositories

`mirror_content_view_retain_package_versions: 1` keeps only the latest version
of each non-modular package (N keeps N). Pulp skips the older versions at sync,
so they are never downloaded; modular packages (EL8 module streams) are all
kept, since a stream may need a version that is not the newest. Katello allows
a retention count only with mirroring policy `additive`, so the repositories
are additive then: a package the source drops stays in the copy until a newer
version of it arrives. The RPM count check can only verify that each copy holds
some RPMs and no more than the source.

`mirror_content_view_exclude_repositories` leaves repositories of the source
view out (`Product/Repository`), with their activation key overrides and
their GPG keys unless another repository names them.

## Requirements

The collection `theforeman.foreman` (a dependency of this collection, installed
with it) and the Python package `requests` on the controller.

## Variables

| Variable | Default | Meaning |
|---|---|---|
| `mirror_content_view_source` | required | Registered result of `published_content_view_info` for the source |
| `mirror_content_view_organization` | required | Target organization, name or label |
| `mirror_content_view_sync_plan` | `""` | Existing target sync plan to attach the products to; empty attaches none |
| `mirror_content_view_download_policy` | `immediate` | `immediate` keeps a full copy; `on_demand` fetches from the source on first use |
| `mirror_content_view_exclude_repositories` | `[]` | Repositories of the source view to leave out, each `Product/Repository` |
| `mirror_content_view_retain_package_versions` | `0` | `0` copies every version; `N` keeps the N latest of each non-modular package |
| `mirror_content_view_sync_timeout` | `3600` | Seconds to wait for each repository's sync |

## Connection

Two servers, two connections, never mixed:

- the **source** is read by `published_content_view_info` with its own
  options in the play;
- the **target** - every call of the role - from the environment
  (`FOREMAN_SERVER_URL`, `FOREMAN_USERNAME`, `FOREMAN_PASSWORD`,
  `FOREMAN_VALIDATE_CERTS`) or `module_defaults` for both action groups
  `group/theforeman.foreman.foreman` and `group/aursu.katello.katello`.

## Example

```yaml
- hosts: localhost
  gather_facts: false
  module_defaults:
    group/theforeman.foreman.foreman: &target
      server_url: "{{ lookup('env', 'TARGET_URL') }}"
      username: "{{ lookup('env', 'TARGET_USER') }}"
      password: "{{ lookup('env', 'TARGET_TOKEN') }}"
    group/aursu.katello.katello: *target
  tasks:
    - name: Read what Live hosts of Example_EL9 receive on the source
      aursu.katello.published_content_view_info:
        server_url: "{{ lookup('env', 'SOURCE_URL') }}"
        username: "{{ lookup('env', 'SOURCE_USER') }}"
        password: "{{ lookup('env', 'SOURCE_TOKEN') }}"
        organization: Example
        content_view: Example_EL9
        lifecycle_environment: Live
        activation_keys: [Example_EL9_Live]
      register: source

    - name: Build the same on the target
      ansible.builtin.include_role:
        name: aursu.katello.mirror_content_view
      vars:
        mirror_content_view_source: "{{ source }}"
        mirror_content_view_organization: Example
```

`--check` is meaningful only once the copy exists: on a first run the later
steps look up objects the earlier ones would have created.
