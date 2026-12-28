# Development notes — aursu.katello

One note per change: what it is, why it was made, how it works, where each part
is defined, and the alternatives that lost. Numbered in the order the changes
landed. Not part of the published collection (`build_ignore`).

| # | Release | Subject |
|---|---|---|
| [01](01-collection-scope.md) | 1.0.0 | Why a collection of its own, and what it does not do |
| [02](02-katello-api.md) | 1.0.0 | `KatelloApi`: the transport every module shares |
| [03](03-foreman-task.md) | 1.0.0 | `ForemanTask`: waiting for a task and judging its result |
| [04](04-repository-sync.md) | 1.0.0 | `repository_sync`: one repository into Library, changed by result |
| [05](05-content-view-packages.md) | 1.0.0 | `content_view_packages`: named builds into the version hosts see |
| [06](06-ship-builds-role.md) | 1.0.0 | `ship_builds`: the role that composes the two modules |
| [07](07-unit-tests-and-ci.md) | 1.0.0 | Unit tests on an in-memory Katello, and the test workflow |
| [08](08-release-workflow.md) | 1.0.0 | Release by tag: pre-flight, tests, Galaxy, GitHub release |
| [09](09-mirror-content-view.md) | 1.1.0 | `mirror_content_view`: copy a published view into another Katello |
| [10](10-update-timeout.md) | 1.1.1 | Default wait for the incremental update: 3600 → 7200 s |
| [11](11-ci-without-galaxy.md) | 1.1.1 | CI lint without Galaxy: the dependency from its GitHub release |
