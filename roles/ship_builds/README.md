# Ansible Role: ship_builds

Ships named RPM builds from an upstream yum repository to the hosts that consume
a Katello content view, and nothing besides them:

1. `aursu.katello.repository_sync` syncs the Library repository the builds
   arrive in;
2. `aursu.katello.content_view_packages` adds every package of the named
   builds to the content view version the named lifecycle environments serve
   (one incremental update, verified afterwards).

The other repositories of the view keep their state: unlike a publish, nothing
the sync plans brought into Library elsewhere reaches the hosts.

Both steps are API calls. They run once, on the controller
(`delegate_to: localhost`, `run_once`), whatever hosts the play targets.

## Variables

| Variable | Default | Meaning |
|---|---|---|
| `ship_builds_organization` | required | Organization name or label |
| `ship_builds_product` | required | Product of the Library repository |
| `ship_builds_repository` | required | Library repository the builds are synced into and taken from |
| `ship_builds_content_view` | required | Content view (not composite) |
| `ship_builds_lifecycle_environments` | required | Environments that get the new version; all must serve the same version now |
| `ship_builds_nvrs` | required | Source NVRs, e.g. `httpd-2.4.71-8.el9` for `httpd-2.4.71-8.el9.src.rpm` |
| `ship_builds_description` | `""` | Description of the new version; empty names the builds |
| `ship_builds_sync_timeout` | `3600` | Seconds to wait for the sync |
| `ship_builds_update_timeout` | `3600` | Seconds to wait for the incremental update |

## Connection

From the environment: `FOREMAN_SERVER_URL`, `FOREMAN_USERNAME`,
`FOREMAN_PASSWORD` (a personal access token), `FOREMAN_VALIDATE_CERTS`; or
`module_defaults` for the action group `group/aursu.katello.katello`.

## Example

```yaml
- hosts: localhost
  gather_facts: false
  roles:
    - role: aursu.katello.ship_builds
      vars:
        ship_builds_organization: Example
        ship_builds_product: Example
        ship_builds_repository: ExampleLocal_EL9
        ship_builds_content_view: Example_EL9
        ship_builds_lifecycle_environments: [Live]
        ship_builds_nvrs: [httpd-2.4.71-8.el9]
```

`--check` syncs nothing and adds nothing: it shows which packages the
environments lack today.
