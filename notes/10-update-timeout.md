# 10 — Default wait for the incremental update: 3600 → 7200 s

## What

| File | Purpose |
|---|---|
| `plugins/modules/content_view_packages.py` | option `timeout`: default 7200, documented why |
| `roles/ship_builds/defaults/main.yml`, `meta/argument_specs.yml`, `README.md` | `ship_builds_update_timeout`: default 7200 |

`ship_builds_sync_timeout` and `repository_sync`'s `timeout` stay at 3600: a
sync of one repository was never close to it.

## Why

The first production run of `ship_builds` (2026-12-28) added two PHP builds,
33 packages, to a 17-repository view whose environments served a version made
by a plain publish. The Foreman task ran 6016 s and succeeded. The role gave
up at 3600 s with `still running after 3600 s`, so the play failed while the
change it asked for went on to complete. A rerun answered `changed=false`.

The time does not depend on the number of packages added. A publish of a view
without filters does not copy content: each repository of the new version
points at the Library repository's Pulp version, which Katello calls a *soft
copy* (`Katello::Repository#soft_copy_of_library?`). Before it adds units, an
incremental update turns every soft-copy yum repository of the view into a
real copy of the old snapshot, `CopyContent` with `copy_all` and `remove_all`,
so that content synced into Library since the publish stays out
(`Actions::Katello::ContentViewVersion::IncrementalUpdate#plan`, Katello
4.21.1.1, the block commented "Pre-copy content if dest_repo is a soft copy of
its library instance"). In that run, the copy of an EPEL repository with
26,867 packages alone took 83 minutes. Other incremental updates on the same
Foreman, of views with EPEL, OS and AppStream, took 4797–5157 s.

7200 s covers that run with a 20 % margin. A second incremental update
without a publish in between should skip the copy: its repositories are no
longer soft copies. That is read from the code and not measured yet.

## Why not

- **No limit, or a very large one.** The wait is the only thing that ends a
  play whose task hangs in Pulp. Two hours is the order of what has been seen;
  a day would hide a stuck task until somebody looked.
- **Raise it only in the caller's playbook.** The caller did that too, but the
  default is what the next caller gets, and the default failed on the first
  real view.
- **Scale the wait with the size of the view.** The cost is Pulp's copy speed
  on one server, not a property of the view the module can read. A rule
  derived from one run would be a guess dressed as a formula.
- **Change the sync timeout as well.** No evidence it is short.
