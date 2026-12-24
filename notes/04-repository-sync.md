# 04 — `repository_sync`: one repository into Library, changed by result

## What

| File | Purpose |
|---|---|
| `plugins/modules/repository_sync.py` | the module; class `RepositorySync`, `main()` only builds it and calls `run()` |
| `plugins/module_utils/organization.py` | `Organization.find` (exact name or label); `NotFoundError` |
| `plugins/module_utils/repository.py` | `LibraryRepository`: `find`, `reread`, `sync` |
| `plugins/module_utils/katello_api.py` | `ARGUMENT_SPEC` (connection options) and `from_module` added |
| `tests/sanity/ignore-2.21.txt` | `missing-gplv3-license` ignored: the check expects ansible-core's GPLv3 header, this collection is MIT |

## Why

The first half of the operation: bring the upstream state into Library, and
say honestly whether anything arrived.

## How

1. Organization by exact name or label; product by exact name inside it;
   repository by exact name inside the product, restricted to Library
   (`library=true`). Anything but exactly one match fails with the name and
   the count: a typo never falls back to a similar object.
2. The repository's `version_href` (its current Pulp repository version) is
   kept.
3. `POST /katello/api/repositories/:id/sync` with an empty body: a plain sync
   by the repository's own settings (feed, mirroring policy). The task is
   waited for with `ForemanTask.wait`; anything but `success` fails.
4. The repository is read again. `changed` = the version changed. Pulp makes
   no new version when the content is the same, so an unchanged repository
   reports `changed: false`.
5. Check mode: steps 1–2, nothing posted, `changed: true` — whether a sync
   brings content cannot be known without running it.

Connection options are shared by every module (`KatelloApi.ARGUMENT_SPEC`)
and fall back to `FOREMAN_SERVER_URL`, `FOREMAN_USERNAME`, `FOREMAN_PASSWORD`,
`FOREMAN_VALIDATE_CERTS` — the names theforeman.foreman uses, so an existing
environment works unchanged.

## Rejected alternatives

- **`changed: true` for every sync** (theforeman.foreman): a play then cannot
  tell "new build arrived" from "nothing to do", and every run looks like a
  change.
- **Compare package counts or `last_contents_changed`**: counts miss an
  update that replaces one build with another; the timestamp belongs to any
  earlier sync too. The Pulp version is what a new state produces.
- **`supports_check_mode=False`**: a dry run would then skip the module
  entirely and never check that the names exist.
- **Expose `incremental`, `skip_metadata_check`, `validate_contents`**: none
  is needed for the operation; the repository's own settings decide.
- **Look products and repositories up by `search=`**: the `name` parameter of
  both indexes is an exact match (checked: `name=WebLocal` returns nothing
  when `WebLocal_EL9` exists), which is what a precise lookup needs.

## Verification

2026-12-23/24, `rockylinux:10.3.20261112.0-ansible` (ansible-core 2.21):

- check mode against a production Foreman (GET only): existing repository →
  `changed: true`, id 4747, `version_before` = `version_after` = `…/versions/104/`,
  empty `task_id`; wrong product, wrong repository, wrong organization → failed
  with "…: 0 matches"; missing `organization` → Ansible's own refusal;
- the sync path on a stub API (no server): new version → `changed = True`;
  same version → `changed = False`; task result `warning` → `ForemanTaskError`;
- `ansible-test sanity` (compile, import, pep8, validate-modules, ignores) on
  Python 3.12: clean.

Real sync, 2026-12-24, production Foreman, repository whose upstream had not
changed since the nightly sync: task succeeded in 4 s, Pulp version stayed
`…/versions/104/`, module reported `changed: false`.
