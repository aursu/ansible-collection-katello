# -*- coding: utf-8 -*-
# Copyright (c) 2026 Alexander Ursu <alexander.ursu@gmail.com>
# MIT License (see LICENSE file or https://opensource.org/licenses/MIT)
# SPDX-License-Identifier: MIT
"""A Katello organization, found by its name or label."""

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

from dataclasses import dataclass


class NotFoundError(LookupError):
    """A named object that does not exist, or is not unique, on the server."""


@dataclass(frozen=True)
class Organization:
    """The scope every other name is looked up in."""

    organization_id: int
    name: str
    label: str

    @classmethod
    def find(cls, api, name):
        # type: (object, str) -> Organization
        """The organization whose name or label is exactly `name`."""
        matches = [record for record in api.get_all('/katello/api/organizations')
                   if name in (record['name'], record['label'])]
        if len(matches) != 1:
            raise NotFoundError('organization {0!r}: {1} matches'.format(name, len(matches)))
        return cls(matches[0]['id'], matches[0]['name'], matches[0]['label'])
