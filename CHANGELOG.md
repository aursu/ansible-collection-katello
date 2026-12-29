# Changelog

All notable changes to `aursu.katello` are documented here.

This project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.1.1] - 2026-12-28

### Changed

- Default wait for the incremental update raised from 3600 to 7200 seconds
  (`content_view_packages` option `timeout`, role variable
  `ship_builds_update_timeout`). The first incremental update after a publish
  copies every repository of the view; on a view with EPEL it ran 100 minutes,
  and the wait gave up while the task went on to succeed.

## [1.1.0] - 2026-12-24

### Added

- Module `published_content_view_info`: describe, read-only, a content view as
  hosts registered to it in one lifecycle environment receive it - repositories
  with publication URL, upstream feed, protection, GPG key and RPM count; the
  GPG keys; named activation keys with host collections and repository
  overrides.
- Role `mirror_content_view`: copy such a description into an organization of
  another Katello - GPG keys, products and repositories fed from the source's
  publications, the environment, the content view, a version published only
  when Katello reports `needs_publish` and promoted, host collections,
  activation keys with overrides - then compare RPM counts with the source.
  Optionally latest-only (`mirror_content_view_retain_package_versions`) and
  without some of the source's repositories
  (`mirror_content_view_exclude_repositories`).
- Filters `mirror_plan` and `rpm_count_mismatches`, the role's computing part.
- Dependency on `theforeman.foreman` (>=6.0.0,<7.0.0) for the role's object
  management.

## [1.0.0] - 2026-12-24

### Added

- Module `repository_sync`: sync one repository into Library; `changed` only
  when the Pulp repository version changed.
- Module `content_view_packages`: add every package of named RPM builds from a
  Library repository to the content view version named lifecycle environments
  serve, by one incremental update, verified afterwards.
- Role `ship_builds`: `repository_sync`, then `content_view_packages`.
- Action group `katello` for the connection options in `module_defaults`.
- Unit tests on an in-memory Katello; GitHub Actions workflow `test`
  (unit tests, sanity, ansible-lint, ansible-doc).
- GitHub Actions workflow `release`: on a tag `v*`, pre-flight (tag matches
  `galaxy.yml`, version free on Galaxy), unit tests, publish to Galaxy,
  GitHub release with the tarball.
