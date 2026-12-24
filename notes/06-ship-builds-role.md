# 06 — `ship_builds`: the role that composes the two modules

## What

| File | Purpose |
|---|---|
| `roles/ship_builds/tasks/main.yml` | `repository_sync`, then `content_view_packages`, then a one-line report |
| `roles/ship_builds/meta/argument_specs.yml` | the role's variables, validated before the first task |
| `roles/ship_builds/defaults/main.yml` | defaults for the optional variables only |
| `roles/ship_builds/meta/main.yml`, `README.md` | Galaxy metadata, usage |
| `meta/runtime.yml` | action group `katello` (both modules) for `module_defaults` |
| `plugins/modules/content_view_packages.py` | refuses empty `lifecycle_environments` or `builds` |
| `galaxy.yml`, `CHANGELOG.md`, `.ansible-lint` | `license` as a list, tag `infrastructure`, a changelog: what ansible-lint's `production` profile requires |

## Why

The operation a caller (CI on a tag, an operator) wants is one step: "these
builds, from this repository, to these environments of this view". The role
is that step; the modules stay usable on their own.

## How

- Six required variables, three optional ones (`ship_builds_description`,
  `ship_builds_sync_timeout`, `ship_builds_update_timeout`). The required ones
  have **no default**: an empty list default would satisfy "required" in the
  argument spec and reach the module.
- Both module calls are API calls: `delegate_to: localhost` and `run_once`,
  so the role does the same thing whatever hosts the play targets, once.
- The connection is not a role variable. It comes from the environment
  (`FOREMAN_SERVER_URL`, …) or from `module_defaults` for
  `group/aursu.katello.katello`, so a token never travels through role vars.
- In check mode the sync posts nothing and the update lists what the
  environments lack against the current Library.
- Private registers are `_ship_builds_*`: underscore for private, the role
  prefix for ansible-lint's `var-naming[no-role-prefix]`.
- `# noqa: args[module]` on the two module tasks: the linter cannot see that
  the required connection options come from the environment or
  `module_defaults`.

## Rejected alternatives

- **Connection options as role variables**: puts the token into play vars and
  logs; the environment and `module_defaults` already cover it.
- **Default `[]` for the lists**: passes argument validation and fails later,
  or does nothing silently.
- **Skip the sync when the build is already in Library**: the module would
  need to guess; a sync without upstream changes costs seconds and reports
  `changed: false`.
- **A role per module**: each module is already one task.

## Verification

2026-12-24, ansible-core 2.21, `--check` against a production Foreman (GET
only), connection through `module_defaults` for the action group:

- test view, build already in its served version: sync `changed` (check
  mode), update `ok`, report "KatelloCollectionTest_EL9 in Library: 2.1 -> 2.1,
  nothing to add";
- production view, build not yet in Live: update `changed`, report lists the
  nine packages, version stays 83.0 (check mode);
- `ship_builds_nvrs` missing: refused by argument validation before any task;
- `ansible-lint`: passed, profile `production`; `ansible-test sanity`
  (compile, import, pep8, validate-modules, ignores, yamllint): clean;
  `ansible-galaxy collection build`: 33 files, `notes/` excluded.

A first test run with `-i localhost,` failed with ssh to localhost: an
explicit `localhost` in the inventory takes the ssh connection, and
`delegate_to: localhost` follows it. Without it Ansible uses the implicit
local host.
