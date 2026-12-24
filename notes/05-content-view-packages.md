# 05 — `content_view_packages`: named builds into the version hosts see

## What

| File | Purpose |
|---|---|
| `plugins/modules/content_view_packages.py` | the module; class `ContentViewPackages` |
| `plugins/module_utils/build.py` | `Build`: the packages of one source RPM in one repository; `find`, `missing_from` |
| `plugins/module_utils/content_view.py` | `LifecycleEnvironment`, `ContentView` (plain views only), `ContentViewVersion` (`served_in`, `served_in_all`, `incremental_update`), `StateError` |
| `tests/sanity/ignore-2.21.txt` | the same GPL-header ignore for this module |

## Why

The second half of the operation and the reason for the collection: a build
that is in Library reaches the content view version that named environments
serve, and nothing else changes.

## Unit of selection: a build, not a package name

Found while checking the module against a production view: Library held
`httpd-2.4.71-8`, the Live version did not. That build is nine binary packages
(`httpd`, `httpd-apr`, `httpd-tools`, `mod_ssl`, `mod_status`, …). Adding
only the packages someone names would publish `httpd-2.4.71-8` next to
`mod_ssl-2.4.71-7`: with dependency resolution off, hosts would get an
inconsistent set and fail to update. The operator therefore names **builds**
by source NVR (`httpd-2.4.71-8.hs.el9`, i.e. `….src.rpm` without the suffix),
and the module takes every binary package whose `sourcerpm` is that file.

Naming the exact build also removes any version comparison from the module:
no "newest" to compute, no rpmvercmp to get wrong. The build that CI just
produced is the build that is shipped.

## How

1. Organization; content view by exact name, composite refused; every named
   lifecycle environment by exact name; the Library repository.
2. The version each named environment serves. They must all serve the same
   one, or the module refuses: promoting one new version to environments that
   held different versions would silently move some of them backwards or
   forwards by more than the named builds.
3. The view's copy of the Library repository in the first environment
   (`library_instance_id` links a copy to its Library repository). All named
   environments serve the same version, so the copies hold the same content.
4. For each build: its packages in Library (`search=sourcerpm = "<nvr>.src.rpm"`,
   refused when there are none), minus those already in the copy. Katello
   package ids are content-unit ids, the same in every repository, so the
   comparison is by id.
5. Nothing missing: `changed: false`, nothing posted. Check mode: `changed`
   says whether something is missing, `added` lists it, nothing posted.
6. Otherwise one `POST /katello/api/content_view_versions/incremental_update`:
   the served version, exactly the named environments, exactly the missing
   package ids, `resolve_dependencies: false`, a description naming the
   builds. The task is waited for.
7. **Verification**, not "exit 0": the environments must now serve one new
   version, and in each of them the view's copy must hold every added
   package. Anything else fails with what is wrong.

## Rejected alternatives

- **Package names** as input: see above, splits builds.
- **"Newest build of a source name"**: needs EVR comparison in the module and
  can pick a build nobody meant to ship (one uploaded after the one CI is
  shipping).
- **`resolve_dependencies: true`** (Katello's default): Katello would copy
  whatever it decides the packages depend on, from any repository of the
  view; the result is no longer "exactly these builds".
- **Promote the new version everywhere the old one was**: the environments
  are named by the caller; an environment not named keeps its version.
- **Read the version from the task output**: the environments are read again
  instead; that is what hosts see and what the verification needs anyway.

## Verification

2026-12-24, `rockylinux:10.3.20261112.0-ansible` (ansible-core 2.21):

- **check mode against a production Foreman** (GET only), view with 17
  repositories, version `83.0` in all five environments:
  - `httpd-2.4.71-8.hs.el9` → Live: `changed: true`, nine packages listed
    (`httpd`, `httpd-apr`, `httpd-apr-util`, `httpd-devel`,
    `httpd-filesystem` (noarch), `httpd-tools`, `mod_ssl`, `mod_status`,
    `mod_wm`), `task_id` empty;
  - `httpd-2.4.71-7.hs.el9` (already published) → all five environments:
    `changed: false`, nothing listed;
  - unknown build, unknown environment, a view without that repository:
    refused with the name and the count;
- **stub API** (no server): update posted with exactly the missing ids and the
  named environments, version `83.0` → `83.1`, `changed: true`; nothing
  missing → no POST; environments on `82.0` and `83.0` → refused, no POST;
  a package absent after the update → fails; version unchanged after the
  update → fails; check mode → listed, no POST;
- `ansible-test sanity` (compile, import, pep8, validate-modules, ignores):
  clean.

Real incremental update, 2026-12-24, production Foreman, on a test content view
with no activation key and no host, holding one repository; version `2.0`
published without the nine packages of `httpd-2.4.71-8.hs.el9`:

- check mode: `changed: true`, nine packages, nothing posted;
- real run, environments `[Library]`: `2.0` → `2.1`, nine packages added,
  verification passed (task 1.5 min);
- the same call again: `changed: false`, nothing posted;
- the published repodata of the view's copy equals the Library repository's:
  128 = 128 packages, nothing missing, nothing extra.

Found on the way: `repos_units` on publish (documented as "the list of units
in each repo") is ignored for a plain content view; the publish took all
packages. A test gap has to be made with an exclude filter, which the
incremental update then ignores, as filters apply at publish only.
