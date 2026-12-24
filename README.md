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
| `published_content_view_info` | describe, read-only, what hosts registered to a content view in one environment receive: repositories with their publication URLs, GPG keys, named activation keys with their overrides |

| Role | Operation |
|---|---|
| `ship_builds` | `repository_sync`, then `content_view_packages`: named builds from an upstream repository to a view's environments ([README](roles/ship_builds/README.md)) |
| `mirror_content_view` | copy a content view, as one environment of another Katello serves it, into an organization: repositories fed from the source's publications, published, promoted, activation keys, RPM counts compared ([README](roles/mirror_content_view/README.md)) |

| Filter | Operation |
|---|---|
| `mirror_plan` | turn a `published_content_view_info` result into the `theforeman.foreman` module arguments a copy needs |
| `rpm_count_mismatches` | compare a source and its copy repository by repository |

Connection options for the modules: environment `FOREMAN_SERVER_URL`,
`FOREMAN_USERNAME`, `FOREMAN_PASSWORD`, `FOREMAN_VALIDATE_CERTS`, or
`module_defaults` for the action group `group/aursu.katello.katello`.

Install from Ansible Galaxy:

```
ansible-galaxy collection install aursu.katello:==1.0.0
```

Changes: [CHANGELOG.md](CHANGELOG.md).

Requirements: Foreman with Katello, API v2. The modules need no Python
packages beyond ansible-core; the API is called with `ansible.module_utils.urls`.
The role `mirror_content_view` creates objects with `theforeman.foreman`
(installed as a dependency of this collection), which needs the Python package
`requests` on the controller.

## License

MIT
