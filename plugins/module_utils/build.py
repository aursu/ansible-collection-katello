# -*- coding: utf-8 -*-
# Copyright (c) 2026 Alexander Ursu <alexander.ursu@gmail.com>
# MIT License (see LICENSE file or https://opensource.org/licenses/MIT)
# SPDX-License-Identifier: MIT
"""One RPM build: every binary package made from one source RPM."""

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

from dataclasses import dataclass
from typing import Dict

from ansible_collections.aursu.katello.plugins.module_utils.organization import NotFoundError


@dataclass(frozen=True)
class Build:
    """A build named by its source NVR (e.g. httpd-2.4.71-8.el9), with its packages in one repository."""

    nvr: str
    packages: Dict[int, str]    # Katello package id -> NVRA; ids are the same in every repository

    @classmethod
    def find(cls, api, repository_id, nvr):
        # type: (object, int, str) -> Build
        """The build's packages in the repository; refuses a build the repository does not hold."""
        build = cls.in_repository(api, repository_id, nvr)
        if not build.packages:
            raise NotFoundError('build {0!r}: no packages in repository {1}'.format(nvr, repository_id))
        return build

    @classmethod
    def in_repository(cls, api, repository_id, nvr):
        # type: (object, int, str) -> Build
        records = api.get_all('/katello/api/packages', repository_id=repository_id,
                              search='sourcerpm = "{0}.src.rpm"'.format(nvr))
        return cls(nvr, {record['id']: record['nvra'] for record in records})

    def missing_from(self, api, repository_id):
        # type: (object, int) -> Build
        """The part of this build that the other repository lacks."""
        present = self.in_repository(api, repository_id, self.nvr).packages
        return Build(self.nvr, {package_id: nvra for package_id, nvra in self.packages.items()
                                if package_id not in present})
