# 02 — `KatelloApi`: the transport every module shares

## What

`plugins/module_utils/katello_api.py`:

| Name | Purpose |
|---|---|
| `KatelloApi` | one Foreman server: `get`, `get_all` (every page of an index call), `post`; JSON in, JSON out |
| `KatelloApiError` | a refused request, carrying the method, path, HTTP code and the first 500 characters of the server's answer |

## Why

Every module needs the same three things: authenticate, read paged indexes,
send a JSON body. One class keeps the token in one place; no module builds a
URL or an `Authorization` header itself.

## How

- `open_url` from `ansible.module_utils.urls` with `force_basic_auth`: Foreman
  accepts a personal access token as the password of HTTP basic auth.
  Certificate checks stay on unless the caller turns them off.
- `get_all` asks for pages of `PAGE_SIZE` (200) and stops at the first empty
  page or when `subtotal` (the count after the search filter; `total` as a
  fallback) is reached.
- An HTTP error becomes `KatelloApiError` with the server's message. Katello
  explains refusals in the body (`displayMessage`), which is what an operator
  needs to see in the failed task.

## Rejected alternatives

- **`requests` or `apypie`**: a Python dependency on the controller for what
  `open_url` already does.
- **`fetch_url(module, …)`**: ties the class to an `AnsibleModule`. The class
  takes plain arguments instead, so unit tests and the live check below drive
  it without a module.
- **Reading apidoc at runtime to build calls** (what `apypie` does): the few
  calls this collection makes are written out, and a call that does not exist
  fails loudly with the server's 404.

## Verification

2026-12-23, against a production Foreman 3.19 with Katello, GET only, in the
`rockylinux:10.3.20261112.0-ansible` image:

- organisations listed; one repository read by id;
- an organisation's 79 repositories read in pages of 20: 79 records, 79 distinct ids;
- a missing id: `KatelloApiError` "GET /katello/api/repositories/999999999:
  HTTP 404 {"displayMessage":"Could not find repository resource …".

`post` is not exercised yet: its first use is the repository sync.
