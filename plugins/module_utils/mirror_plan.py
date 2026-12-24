# -*- coding: utf-8 -*-
# Copyright (c) 2026 Alexander Ursu <alexander.ursu@gmail.com>
# MIT License (see LICENSE file or https://opensource.org/licenses/MIT)
# SPDX-License-Identifier: MIT
"""How a target organization copies a published content view, as theforeman.foreman module arguments."""

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

from typing import List, Mapping


class MirrorPlanError(ValueError):
    """A published view the mirror cannot copy."""


class MirrorPlan:
    """The objects a copy needs, from a published_content_view_info result and the target organization's label.

    Each repository is fed from the source's publication of it, so the copy serves exactly what the
    source environment serves. A protected publication (one that needs a client certificate) falls
    back to the source repository's own upstream feed.
    """

    def __init__(self, source, organization_label):
        # type: (Mapping, str) -> None
        self._source = source
        self._organization_label = organization_label
        self._refuse_what_cannot_be_copied()

    def products(self):
        # type: () -> List[dict]
        seen = {}
        for repository in self._source['repositories']:
            seen.setdefault(repository['product'], {'name': repository['product'],
                                                    'label': repository['product_label']})
        return list(seen.values())

    def repositories(self):
        # type: () -> List[dict]
        return [{
            'product': repository['product'],
            'name': repository['name'],
            'label': repository['label'],
            'url': repository['upstream_url'] if repository['protected'] else repository['publication_url'],
            'unprotected': not repository['protected'],
            'gpg_key': repository['gpg_key'],
        } for repository in self._source['repositories']]

    def content_view_repositories(self):
        # type: () -> List[dict]
        return [{'name': repository['name'], 'product': repository['product']}
                for repository in self._source['repositories']]

    def host_collections(self):
        # type: () -> List[str]
        return sorted({name for key in self._source['activation_keys'] for name in key['host_collections']})

    def activation_keys(self):
        # type: () -> List[dict]
        content_view_environment = '{0}/{1}'.format(self._source['lifecycle_environment']['label'],
                                                    self._source['content_view']['label'])
        return [{
            'name': key['name'],
            'description': key['description'],
            'content_view_environments': [content_view_environment],
            'host_collections': list(key['host_collections']),
            'unlimited_hosts': key['unlimited_hosts'],
            'max_hosts': None if key['unlimited_hosts'] else key['max_hosts'],
            'release_version': key['release_version'],
            'service_level': key['service_level'],
            'content_overrides': [{
                'label': '_'.join((self._organization_label, override['product_label'], override['repository_label'])),
                'override': 'enabled' if override['enabled'] else 'disabled',
            } for override in key['content_overrides']],
        } for key in self._source['activation_keys']]

    def as_dict(self):
        # type: () -> dict
        return {
            'products': self.products(),
            'repositories': self.repositories(),
            'content_view_repositories': self.content_view_repositories(),
            'host_collections': self.host_collections(),
            'activation_keys': self.activation_keys(),
        }

    def _refuse_what_cannot_be_copied(self):
        # type: () -> None
        not_yum = [repository['name'] for repository in self._source['repositories']
                   if repository['content_type'] != 'yum']
        if not_yum:
            raise MirrorPlanError('only yum repositories can be mirrored: {0}'.format(', '.join(not_yum)))
        no_feed = [repository['name'] for repository in self._source['repositories']
                   if repository['protected'] and not repository['upstream_url']]
        if no_feed:
            raise MirrorPlanError('protected publication and no upstream feed to fall back to: {0}'.format(
                ', '.join(no_feed)))


def rpm_count_mismatches(source, copy):
    # type: (Mapping, Mapping) -> List[str]
    """Publication-fed repositories whose copy does not hold as many RPMs as the source; matched by labels."""
    copied = {(repository['product_label'], repository['label']): repository['rpm_count']
              for repository in copy['repositories']}
    mismatches = []
    for repository in source['repositories']:
        if repository['protected']:
            continue
        count = copied.get((repository['product_label'], repository['label']), 'missing')
        if count != repository['rpm_count']:
            mismatches.append('{0}/{1}: source {2}, copy {3}'.format(
                repository['product'], repository['name'], repository['rpm_count'], count))
    return mismatches
