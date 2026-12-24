# 07 — Unit tests on an in-memory Katello, and the test workflow

## What

| File | Purpose |
|---|---|
| `tests/unit/fake_katello.py` | `FakeKatello`: answers every GET/POST the collection makes from in-memory state and records the POSTs; `FakeModule`: params, `check_mode`, `exit_json`/`fail_json` as exceptions |
| `tests/unit/plugins/module_utils/test_transport.py` | `KatelloApi`: paging stops at `subtotal`, POST shape and basic auth, HTTP error carries the server message; `ForemanTask`: polling, `warning` refused, `paused` ends the wait, timeout |
| `tests/unit/plugins/modules/test_repository_sync.py` | changed by new content only, check mode posts nothing, warning fails, unknown names refused |
| `tests/unit/plugins/modules/test_content_view_packages.py` | exact POST body, repeat call and already-served build post nothing, check mode, every refusal, both verification failures, task failure |
| `.github/workflows/test.yml` | jobs `unit`, `sanity`, `lint`, `docs` on push to `main` and on pull requests |

## Why

The checks so far were one-off scripts against stubs and check-mode runs
against a production Foreman. Neither runs on a pull request. The refusal and
verification paths in particular can only be exercised against a server
in a state that should never exist, so they need a fake.

## How

- **One fake for the whole collection.** `FakeKatello` models one
  organization: Library and Live serve version `2.0` of a view whose copies
  hold build `httpd-2.4.71-7.el9`; Library also holds `httpd-2.4.71-8.el9`.
  A sync can bring packages and bump the Pulp version; an incremental update
  adds packages to the copies of the named environments and bumps their
  version. Switches break it on purpose: `served` (environments on different
  versions), `composite`, `task_result`, `update_drops` (a package that does
  not arrive), `update_bumps` (no new version).
- The module classes take the fake through `KatelloApi.from_module`, patched;
  the classes themselves run unmodified.
- Assertions are on what reaches the server (`posts`) as much as on the
  result: "nothing posted" is the point of check mode, of the no-op path and
  of every refusal.
- **Exact versions in CI**: ansible-core 2.21.7, ansible-lint 26.11.1,
  pytest 9.2.0, Python 3.12 — the ones in `rockylinux:10.3.20261112.0-ansible`,
  where everything was verified.
- `docs` renders every module and the role with `ansible-doc`: a YAML error
  in `DOCUMENTATION` or `argument_specs` shows only there (and in the Galaxy
  importer).

## Rejected alternatives

- **`MagicMock` per test** for the API: each test would restate the server's
  answers, and a mock accepts any call, so a wrong path or parameter passes.
  The fake raises on any call it does not know.
- **Integration tests against a real Katello in CI**: there is none to reach
  from GitHub's runners, and a disposable one is a VM-sized install.
- **`ansible-test units`**: needs its own layout conventions and container
  images for the same result as plain pytest with the collection on
  `PYTHONPATH`.

## Verification

2026-12-24 on the build server, `rockylinux:10.3.20261112.0-ansible`:
23 tests passed; `ansible-doc` renders both modules and the role;
`ansible-lint` passed (profile `production`); `ansible-test sanity` clean.
The first run caught a bug in a test itself (the page number was read from
`per_page=`), fixed by parsing the query string.

The workflow itself runs for the first time on this pull request.
