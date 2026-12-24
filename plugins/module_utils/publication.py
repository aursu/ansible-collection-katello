# -*- coding: utf-8 -*-
# Copyright (c) 2026 Alexander Ursu <alexander.ursu@gmail.com>
# MIT License (see LICENSE file or https://opensource.org/licenses/MIT)
# SPDX-License-Identifier: MIT
"""A content view as hosts registered to it in one lifecycle environment receive it."""

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

from dataclasses import asdict, dataclass
from typing import Dict, Sequence, Tuple

from ansible_collections.aursu.katello.plugins.module_utils.content_view import (
    ContentView, ContentViewVersion, LifecycleEnvironment, StateError)
from ansible_collections.aursu.katello.plugins.module_utils.organization import NotFoundError


class ProductLabels:
    """Product labels by product id; a repository record names its product but not the label."""

    def __init__(self, api):
        # type: (object) -> None
        self._api = api
        self._labels = {}  # type: Dict[int, str]

    def of(self, product_id):
        # type: (int) -> str
        if product_id not in self._labels:
            self._labels[product_id] = self._api.get('/katello/api/products/{0}'.format(product_id))['label']
        return self._labels[product_id]


@dataclass(frozen=True)
class PublishedRepository:
    """One repository of the view, as published in the environment."""

    product: str
    product_label: str
    name: str
    label: str
    content_type: str
    content_label: str
    publication_url: str
    upstream_url: str
    protected: bool
    gpg_key: str
    mirroring_policy: str
    download_policy: str
    rpm_count: int

    @classmethod
    def read(cls, api, repository_id, product_labels):
        # type: (object, int, ProductLabels) -> PublishedRepository
        record = api.get('/katello/api/repositories/{0}'.format(repository_id))
        return cls(
            product=record['product']['name'],
            product_label=product_labels.of(record['product']['id']),
            name=record['name'],
            label=record['label'],
            content_type=record['content_type'],
            content_label=record.get('content_label') or '',
            publication_url=record.get('full_path') or '',
            upstream_url=record.get('url') or '',
            protected=not record.get('unprotected', False),
            gpg_key=(record.get('gpg_key') or {}).get('name') or '',
            mirroring_policy=record.get('mirroring_policy') or '',
            download_policy=record.get('download_policy') or '',
            rpm_count=int((record.get('content_counts') or {}).get('rpm') or 0),
        )


@dataclass(frozen=True)
class GpgKey:
    """A content credential of type gpg_key that a repository of the view names."""

    name: str
    content: str

    @classmethod
    def find(cls, api, organization, name):
        # type: (object, object, str) -> GpgKey
        matches = [record for record in api.get_all('/katello/api/content_credentials',
                                                    organization_id=organization.organization_id, name=name)
                   if record['name'] == name]
        if len(matches) != 1:
            raise NotFoundError('content credential {0!r}: {1} matches'.format(name, len(matches)))
        return cls(name, api.get('/katello/api/content_credentials/{0}'.format(matches[0]['id']))['content'])


@dataclass(frozen=True)
class ContentOverride:
    """An activation key's enabled/disabled override for one repository of the view."""

    product_label: str
    repository_label: str
    enabled: bool


@dataclass(frozen=True)
class ActivationKeyProfile:
    """An activation key that registers hosts to the view in the environment, as a host sees it."""

    name: str
    description: str
    unlimited_hosts: bool
    max_hosts: int
    release_version: str
    service_level: str
    host_collections: Tuple[str, ...]
    content_overrides: Tuple[ContentOverride, ...]
    ignored_overrides: Tuple[str, ...]

    @classmethod
    def find(cls, api, organization, name, content_view, environment, repositories):
        # type: (object, object, str, ContentView, LifecycleEnvironment, Sequence[PublishedRepository]) -> ActivationKeyProfile
        """The key `name`; refused unless it registers hosts to exactly this view and environment."""
        matches = [record for record in api.get_all('/katello/api/activation_keys',
                                                    organization_id=organization.organization_id, name=name)
                   if record['name'] == name]
        if len(matches) != 1:
            raise NotFoundError('activation key {0!r}: {1} matches'.format(name, len(matches)))
        record = api.get('/katello/api/activation_keys/{0}'.format(matches[0]['id']))
        targets = [(cve['content_view']['id'], cve['lifecycle_environment']['id'])
                   for cve in record.get('content_view_environments') or []]
        if targets != [(content_view.content_view_id, environment.environment_id)]:
            raise StateError('activation key {0!r} does not register hosts to {1!r} in {2!r} alone'.format(
                name, content_view.name, environment.name))
        overrides, ignored = cls._overrides(api, record['id'], repositories)
        return cls(
            name=record['name'],
            description=record.get('description') or '',
            unlimited_hosts=bool(record.get('unlimited_hosts')),
            max_hosts=int(record.get('max_hosts') or 0),
            release_version=record.get('release_version') or '',
            service_level=record.get('service_level') or '',
            host_collections=tuple(sorted(collection['name'] for collection in record.get('host_collections') or [])),
            content_overrides=overrides,
            ignored_overrides=ignored,
        )

    @staticmethod
    def _overrides(api, key_id, repositories):
        # type: (object, int, Sequence[PublishedRepository]) -> Tuple[Tuple[ContentOverride, ...], Tuple[str, ...]]
        """Overrides of the view's repositories; overrides naming other content take no effect and are listed apart."""
        by_label = {repository.content_label: repository for repository in repositories}
        overrides, ignored = [], []
        for content in api.get_all('/katello/api/activation_keys/{0}/product_content'.format(key_id),
                                   content_access_mode_all='true'):
            enabled = content.get('enabled_content_override')
            if enabled is None:
                continue
            label = content['content']['label']
            repository = by_label.get(label)
            if repository is None:
                ignored.append(label)
            else:
                overrides.append(ContentOverride(repository.product_label, repository.label, bool(enabled)))
        overrides.sort(key=lambda override: (override.product_label, override.repository_label))
        return tuple(overrides), tuple(sorted(ignored))


@dataclass(frozen=True)
class PublishedContentView:
    """What hosts registered to a view in one environment get: repositories, keys, activation keys."""

    organization: Dict[str, str]
    content_view: Dict[str, str]
    lifecycle_environment: Dict[str, str]
    repositories: Tuple[PublishedRepository, ...]
    gpg_keys: Tuple[GpgKey, ...]
    activation_keys: Tuple[ActivationKeyProfile, ...]

    @classmethod
    def read(cls, api, organization, content_view_name, environment_name, activation_key_names):
        # type: (object, object, str, str, Sequence[str]) -> PublishedContentView
        content_view = ContentView.find(api, organization, content_view_name)
        environment = LifecycleEnvironment.find(api, organization, environment_name)
        version = ContentViewVersion.served_in(api, content_view, environment)
        product_labels = ProductLabels(api)
        repositories = sorted(
            (PublishedRepository.read(api, record['id'], product_labels)
             for record in api.get_all('/katello/api/repositories', content_view_id=content_view.content_view_id,
                                       environment_id=environment.environment_id)),
            key=lambda repository: (repository.product, repository.name))
        gpg_keys = [GpgKey.find(api, organization, name)
                    for name in sorted({repository.gpg_key for repository in repositories if repository.gpg_key})]
        activation_keys = [ActivationKeyProfile.find(api, organization, name, content_view, environment, repositories)
                           for name in activation_key_names]
        return cls(
            organization={'name': organization.name, 'label': organization.label},
            content_view={'name': content_view.name, 'label': content_view.label, 'version': version.version},
            lifecycle_environment={'name': environment.name, 'label': environment.label},
            repositories=tuple(repositories),
            gpg_keys=tuple(gpg_keys),
            activation_keys=tuple(activation_keys),
        )

    def as_result(self):
        # type: () -> dict
        """Plain lists and dicts, the shape the module returns."""
        result = asdict(self)
        for key in ('repositories', 'gpg_keys', 'activation_keys'):
            result[key] = list(result[key])
        for activation_key in result['activation_keys']:
            for key in ('host_collections', 'content_overrides', 'ignored_overrides'):
                activation_key[key] = list(activation_key[key])
        return result
