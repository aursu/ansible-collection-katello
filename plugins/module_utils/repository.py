# -*- coding: utf-8 -*-
# Copyright (c) 2026 Alexander Ursu <alexander.ursu@gmail.com>
# MIT License (see LICENSE file or https://opensource.org/licenses/MIT)
# SPDX-License-Identifier: MIT
"""A repository in Library: the copy a sync writes into."""

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

from dataclasses import dataclass

from ansible_collections.aursu.katello.plugins.module_utils.foreman_task import ForemanTask
from ansible_collections.aursu.katello.plugins.module_utils.organization import NotFoundError


@dataclass(frozen=True)
class LibraryRepository:
    """One repository as it sits in Library, with the Pulp version it serves now."""

    repository_id: int
    name: str
    product: str
    version_href: str

    @classmethod
    def find(cls, api, organization, product, name):
        # type: (object, object, str, str) -> LibraryRepository
        """The repository `name` of product `product` in `organization` (an Organization)."""
        products = api.get_all('/katello/api/products',
                               organization_id=organization.organization_id, name=product)
        if len(products) != 1:
            raise NotFoundError('product {0!r} in {1!r}: {2} matches'.format(
                product, organization.name, len(products)))
        records = api.get_all('/katello/api/repositories',
                              product_id=products[0]['id'], name=name, library='true')
        if len(records) != 1:
            raise NotFoundError('repository {0!r} of product {1!r}: {2} matches'.format(
                name, product, len(records)))
        return cls.from_record(records[0])

    @classmethod
    def from_record(cls, record):
        # type: (dict) -> LibraryRepository
        return cls(record['id'], record['name'], record['product']['name'], record.get('version_href') or '')

    def reread(self, api):
        # type: (object) -> LibraryRepository
        return self.from_record(api.get('/katello/api/repositories/{0}'.format(self.repository_id)))

    def sync(self, api, timeout):
        # type: (object, int) -> ForemanTask
        """Starts a sync from the repository's feed and waits for it to succeed."""
        task = api.post('/katello/api/repositories/{0}/sync'.format(self.repository_id), {})
        return ForemanTask.wait(api, task['id'], timeout)
