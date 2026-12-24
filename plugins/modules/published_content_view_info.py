#!/usr/bin/python
# -*- coding: utf-8 -*-
# Copyright (c) 2026 Alexander Ursu <alexander.ursu@gmail.com>
# MIT License (see LICENSE file or https://opensource.org/licenses/MIT)
# SPDX-License-Identifier: MIT

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

DOCUMENTATION = r'''
module: published_content_view_info
short_description: Describe a content view as hosts in one lifecycle environment receive it
description:
  - Reads, and never changes, what a host registered to a content view in one
    lifecycle environment gets - the view's repositories as published there
    (publication URL, upstream feed, protection, GPG key, RPM count), the GPG
    keys they name, and the named activation keys with their host collections
    and repository overrides.
  - The result is what the role C(aursu.katello.mirror_content_view) builds a
    copy from, and what a copy is compared with afterwards.
  - An activation key is refused unless it registers hosts to exactly this view
    and environment. Its overrides of content outside the view take no effect
    on a host and are returned apart, in C(ignored_overrides).
options:
  server_url:
    description: Foreman URL. Environment C(FOREMAN_SERVER_URL).
    type: str
    required: true
  username:
    description: Foreman user. Environment C(FOREMAN_USERNAME).
    type: str
    required: true
  password:
    description: Personal access token or password. Environment C(FOREMAN_PASSWORD).
    type: str
    required: true
  validate_certs:
    description: Verify the server certificate. Environment C(FOREMAN_VALIDATE_CERTS).
    type: bool
    default: true
  organization:
    description: Organization name or label.
    type: str
    required: true
  content_view:
    description: Content view name, exact; not composite.
    type: str
    required: true
  lifecycle_environment:
    description: Lifecycle environment name, exact; it must serve one version of the view.
    type: str
    required: true
  activation_keys:
    description: Activation keys to describe, by exact name; each must register hosts to this view and environment.
    type: list
    elements: str
    default: []
author:
  - Alexander Ursu (@aursu)
'''

EXAMPLES = r'''
- name: Describe what Live hosts of Example_EL9 receive
  aursu.katello.published_content_view_info:
    organization: Example
    content_view: Example_EL9
    lifecycle_environment: Live
    activation_keys:
      - Example_EL9_Live
  register: example_el9_live
'''

RETURN = r'''
organization:
  description: The organization, C(name) and C(label).
  type: dict
  returned: always
content_view:
  description: The view, C(name), C(label) and the C(version) the environment serves.
  type: dict
  returned: always
lifecycle_environment:
  description: The environment, C(name) and C(label).
  type: dict
  returned: always
repositories:
  description: >-
    The view's repositories as published in the environment, by product and name. Each has
    C(product), C(product_label), C(name), C(label), C(content_type), C(content_label),
    C(publication_url), C(upstream_url), C(protected) (the publication needs a client certificate),
    C(gpg_key) (name, empty for none), C(mirroring_policy), C(download_policy), C(rpm_count).
  type: list
  elements: dict
  returned: always
gpg_keys:
  description: The GPG keys the repositories name, C(name) and C(content).
  type: list
  elements: dict
  returned: always
activation_keys:
  description: >-
    The named activation keys. Each has C(name), C(description), C(unlimited_hosts), C(max_hosts),
    C(release_version), C(service_level), C(host_collections) (names), C(content_overrides)
    (C(product_label), C(repository_label), C(enabled)) and C(ignored_overrides) (content labels
    outside the view).
  type: list
  elements: dict
  returned: always
'''

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.aursu.katello.plugins.module_utils.content_view import StateError
from ansible_collections.aursu.katello.plugins.module_utils.katello_api import KatelloApi, KatelloApiError
from ansible_collections.aursu.katello.plugins.module_utils.organization import NotFoundError, Organization
from ansible_collections.aursu.katello.plugins.module_utils.publication import PublishedContentView


class PublishedContentViewInfo:
    """Read one view as published in one environment; never changes anything."""

    ARGUMENT_SPEC = dict(
        KatelloApi.ARGUMENT_SPEC,
        organization=dict(type='str', required=True),
        content_view=dict(type='str', required=True),
        lifecycle_environment=dict(type='str', required=True),
        activation_keys=dict(type='list', elements='str', default=[], no_log=False),
    )

    def __init__(self, module):
        self._module = module

    def run(self):
        params = self._module.params
        api = KatelloApi.from_module(self._module)
        try:
            organization = Organization.find(api, params['organization'])
            published = PublishedContentView.read(api, organization, params['content_view'],
                                                  params['lifecycle_environment'], params['activation_keys'])
        except (KatelloApiError, NotFoundError, StateError) as error:
            self._module.fail_json(msg=str(error))
        self._module.exit_json(changed=False, **published.as_result())


def main():
    PublishedContentViewInfo(AnsibleModule(argument_spec=PublishedContentViewInfo.ARGUMENT_SPEC,
                                           supports_check_mode=True)).run()


if __name__ == '__main__':
    main()
