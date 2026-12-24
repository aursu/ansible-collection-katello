# -*- coding: utf-8 -*-
# Copyright (c) 2026 Alexander Ursu <alexander.ursu@gmail.com>
# MIT License (see LICENSE file or https://opensource.org/licenses/MIT)
# SPDX-License-Identifier: MIT
"""Content views, lifecycle environments, and the version an environment serves."""

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

from dataclasses import dataclass
from typing import Sequence

from ansible_collections.aursu.katello.plugins.module_utils.foreman_task import ForemanTask
from ansible_collections.aursu.katello.plugins.module_utils.organization import NotFoundError


class StateError(Exception):
    """The server is not in the state an operation requires before it, or expects after it."""


@dataclass(frozen=True)
class LifecycleEnvironment:
    environment_id: int
    name: str
    label: str = ''

    @classmethod
    def find(cls, api, organization, name):
        # type: (object, object, str) -> LifecycleEnvironment
        matches = [record for record in api.get_all('/katello/api/environments',
                                                    organization_id=organization.organization_id)
                   if record['name'] == name]
        if len(matches) != 1:
            raise NotFoundError('lifecycle environment {0!r}: {1} matches'.format(name, len(matches)))
        return cls(matches[0]['id'], matches[0]['name'], matches[0].get('label', ''))


@dataclass(frozen=True)
class ContentView:
    content_view_id: int
    name: str
    label: str = ''

    @classmethod
    def find(cls, api, organization, name):
        # type: (object, object, str) -> ContentView
        """A plain (not composite) content view, by exact name."""
        matches = [record for record in api.get_all('/katello/api/content_views',
                                                    organization_id=organization.organization_id, name=name)
                   if record['name'] == name and not record.get('composite')]
        if len(matches) != 1:
            raise NotFoundError('content view {0!r} (not composite): {1} matches'.format(name, len(matches)))
        return cls(matches[0]['id'], matches[0]['name'], matches[0].get('label', ''))

    def repository_in(self, api, environment, library_repository):
        # type: (object, LifecycleEnvironment, object) -> int
        """Id of this view's copy of a Library repository, as published in the environment."""
        matches = [record['id'] for record in api.get_all(
            '/katello/api/repositories', content_view_id=self.content_view_id,
            environment_id=environment.environment_id)
            if record.get('library_instance_id') == library_repository.repository_id]
        if len(matches) != 1:
            raise NotFoundError('{0!r} in {1!r}: {2} copies of repository {3!r}'.format(
                self.name, environment.name, len(matches), library_repository.name))
        return matches[0]


@dataclass(frozen=True)
class ContentViewVersion:
    version_id: int
    version: str

    @classmethod
    def served_in(cls, api, content_view, environment):
        # type: (object, ContentView, LifecycleEnvironment) -> ContentViewVersion
        records = api.get_all('/katello/api/content_view_versions',
                              content_view_id=content_view.content_view_id,
                              environment_id=environment.environment_id)
        if len(records) != 1:
            raise NotFoundError('{0!r} in {1!r}: {2} versions'.format(content_view.name, environment.name, len(records)))
        return cls(records[0]['id'], records[0]['version'])

    @classmethod
    def served_in_all(cls, api, content_view, environments):
        # type: (object, ContentView, Sequence[LifecycleEnvironment]) -> ContentViewVersion
        """The one version every named environment serves; refuses environments that differ."""
        served = [(environment.name, cls.served_in(api, content_view, environment)) for environment in environments]
        if len({version for _, version in served}) != 1:
            raise StateError('{0!r}: the environments serve different versions: {1}'.format(
                content_view.name, ', '.join('{0} {1}'.format(name, v.version) for name, v in served)))
        return served[0][1]

    def incremental_update(self, api, environments, package_ids, description, timeout):
        # type: (object, Sequence[LifecycleEnvironment], Sequence[int], str, int) -> ForemanTask
        """Copies exactly these packages into a new minor version and promotes it to the environments."""
        task = api.post('/katello/api/content_view_versions/incremental_update', {
            'content_view_version_environments': [{
                'content_view_version_id': self.version_id,
                'environment_ids': [environment.environment_id for environment in environments]}],
            'add_content': {'package_ids': list(package_ids)},
            'resolve_dependencies': False,
            'description': description,
        })
        return ForemanTask.wait(api, task['id'], timeout)
