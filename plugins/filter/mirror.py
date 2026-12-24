# -*- coding: utf-8 -*-
# Copyright (c) 2026 Alexander Ursu <alexander.ursu@gmail.com>
# MIT License (see LICENSE file or https://opensource.org/licenses/MIT)
# SPDX-License-Identifier: MIT
"""Filters mirror_plan and rpm_count_mismatches: the computing part of the role mirror_content_view."""

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

from ansible.errors import AnsibleFilterError
from ansible_collections.aursu.katello.plugins.module_utils.mirror_plan import (
    MirrorPlan, MirrorPlanError, rpm_count_mismatches)


def mirror_plan(source, organization_label, excluded=(), retain_package_versions=0):
    try:
        return MirrorPlan(source, organization_label, excluded, retain_package_versions).as_dict()
    except MirrorPlanError as error:
        raise AnsibleFilterError(str(error))


def rpm_count_mismatches_filter(source, copy, excluded=(), retain_package_versions=0):
    try:
        return rpm_count_mismatches(source, copy, excluded, retain_package_versions)
    except MirrorPlanError as error:
        raise AnsibleFilterError(str(error))


class FilterModule:

    def filters(self):
        return {
            'mirror_plan': mirror_plan,
            'rpm_count_mismatches': rpm_count_mismatches_filter,
        }
