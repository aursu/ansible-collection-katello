# Changelog

All notable changes to `aursu.katello` are documented here.

This project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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
