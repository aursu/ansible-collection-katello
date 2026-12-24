# aursu.katello

Precise content operations on Foreman/Katello.

Katello's own way to get a package to hosts is to publish a content view: the
new version freezes the current Library state of **every** repository in the
view. One fresh build of your own package then ships together with whatever the
sync plans pulled from third-party repositories since the last publish.

This collection does one named operation at a time instead:

| Module | Operation |
|---|---|
| `repository_sync` | sync one repository into Library and report whether its content changed |
| `content_view_packages` | add every package of named RPM builds from a Library repository to the content view version named lifecycle environments serve (Katello incremental update), nothing else; verified afterwards |

| Role | Operation |
|---|---|
| `ship_builds` | `repository_sync`, then `content_view_packages`: named builds from an upstream repository to a view's environments ([README](roles/ship_builds/README.md)) |

Connection options for both modules: environment `FOREMAN_SERVER_URL`,
`FOREMAN_USERNAME`, `FOREMAN_PASSWORD`, `FOREMAN_VALIDATE_CERTS`, or
`module_defaults` for the action group `group/aursu.katello.katello`.

Install from Ansible Galaxy:

```
ansible-galaxy collection install aursu.katello:==1.0.0
```

Changes: [CHANGELOG.md](CHANGELOG.md).

Requirements: Foreman with Katello, API v2. No Python packages beyond
ansible-core; the API is called with `ansible.module_utils.urls`.

## License

MIT
