# -*- coding: utf-8 -*-
# Copyright (c) 2026 Alexander Ursu <alexander.ursu@gmail.com>
# MIT License (see LICENSE file or https://opensource.org/licenses/MIT)
# SPDX-License-Identifier: MIT
"""How a target organization copies a published content view, as theforeman.foreman module arguments."""

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

from typing import Iterable, List, Mapping


class MirrorPlanError(ValueError):
    """A published view the mirror cannot copy."""


def without_repositories(source, excluded):
    # type: (Mapping, Iterable[str]) -> dict
    """The source as if its view did not hold the excluded repositories, named 'Product/Repository'.

    Their GPG keys (unless another repository names them) and activation key overrides go too.
    """
    excluded = set(excluded)
    named = {'{0}/{1}'.format(repository['product'], repository['name']) for repository in source['repositories']}
    unknown = sorted(excluded - named)
    if unknown:
        raise MirrorPlanError('excluded repositories the source view does not hold: {0}'.format(', '.join(unknown)))
    repositories = [repository for repository in source['repositories']
                    if '{0}/{1}'.format(repository['product'], repository['name']) not in excluded]
    kept_labels = {(repository['product_label'], repository['label']) for repository in repositories}
    gpg_keys = {repository['gpg_key'] for repository in repositories}
    trimmed = dict(source)
    trimmed['repositories'] = repositories
    trimmed['gpg_keys'] = [key for key in source['gpg_keys'] if key['name'] in gpg_keys]
    trimmed['activation_keys'] = [dict(key, content_overrides=[
        override for override in key['content_overrides']
        if (override['product_label'], override['repository_label']) in kept_labels
    ]) for key in source['activation_keys']]
    return trimmed


class MirrorPlan:
    """The objects a copy needs, from a published_content_view_info result and the target organization's label.

    Each repository is fed from the source's publication of it, so the copy serves exactly what the
    source environment serves. A protected publication (one that needs a client certificate) falls
    back to the source repository's own upstream feed.

    With retain_package_versions N > 0 the copy keeps only the N latest versions of each non-modular
    package (Pulp skips the older ones at sync; modular packages are all kept). Katello allows that
    only with the additive mirroring policy, so a package the source drops stays in the copy until
    a newer version of it arrives.
    """

    def __init__(self, source, organization_label, excluded=(), retain_package_versions=0):
        # type: (Mapping, str, Iterable[str], int) -> None
        if retain_package_versions < 0:
            raise MirrorPlanError('retain_package_versions must not be negative: {0}'.format(retain_package_versions))
        self._source = without_repositories(source, excluded)
        self._organization_label = organization_label
        self._retain_package_versions = retain_package_versions
        self._refuse_what_cannot_be_copied()

    def gpg_keys(self):
        # type: () -> List[dict]
        return list(self._source['gpg_keys'])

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
            'mirroring_policy': 'additive' if self._retain_package_versions else 'mirror_content_only',
            'retain_package_versions_count': self._retain_package_versions or None,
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
            'gpg_keys': self.gpg_keys(),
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


def rpm_count_mismatches(source, copy, excluded=(), retain_package_versions=0):
    # type: (Mapping, Mapping, Iterable[str], int) -> List[str]
    """Publication-fed repositories whose copy does not hold what the source does; matched by labels.

    A full copy must hold as many RPMs as the source. A latest-only copy (retain_package_versions > 0)
    holds fewer, and how many the counts cannot tell: it must hold some if the source has any, and
    never more than the source.
    """
    copied = {(repository['product_label'], repository['label']): repository['rpm_count']
              for repository in copy['repositories']}
    mismatches = []
    for repository in without_repositories(source, excluded)['repositories']:
        if repository['protected']:
            continue
        expected = repository['rpm_count']
        count = copied.get((repository['product_label'], repository['label']))
        if count is None:
            wrong = True
        elif retain_package_versions:
            wrong = count > expected or (expected > 0 and count == 0)
        else:
            wrong = count != expected
        if wrong:
            mismatches.append('{0}/{1}: source {2}, copy {3}'.format(
                repository['product'], repository['name'], expected, 'missing' if count is None else count))
    return mismatches
