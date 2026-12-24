#!/usr/bin/python
# -*- coding: utf-8 -*-
# Copyright (c) 2026 Alexander Ursu <alexander.ursu@gmail.com>
# MIT License (see LICENSE file or https://opensource.org/licenses/MIT)
# SPDX-License-Identifier: MIT

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

DOCUMENTATION = r'''
module: repository_sync
short_description: Sync one Katello repository into Library
description:
  - Starts a sync of one repository from its feed, waits for the task and fails
    unless its result is C(success) (a C(warning) is a failure).
  - C(changed) is true only when the sync produced a new repository version,
    that is when the content in Library changed.
  - In check mode the repository is looked up and nothing is started; the
    result is C(changed=true), since only a real sync can tell whether the
    content changes.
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
  product:
    description: Product name, exact.
    type: str
    required: true
  repository:
    description: Repository name, exact.
    type: str
    required: true
  timeout:
    description: Seconds to wait for the sync task.
    type: int
    default: 3600
author:
  - Alexander Ursu (@aursu)
'''

EXAMPLES = r'''
- name: Sync the repository our CI publishes to
  aursu.katello.repository_sync:
    organization: Example
    product: Example
    repository: ExampleLocal_EL9
'''

RETURN = r'''
repository_id:
  description: Katello id of the Library repository.
  type: int
  returned: always
task_id:
  description: The sync task; empty in check mode.
  type: str
  returned: always
version_before:
  description: Pulp repository version served before the sync.
  type: str
  returned: always
version_after:
  description: Pulp repository version served after the sync; equals version_before in check mode.
  type: str
  returned: always
'''

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.aursu.katello.plugins.module_utils.foreman_task import ForemanTaskError
from ansible_collections.aursu.katello.plugins.module_utils.katello_api import KatelloApi, KatelloApiError
from ansible_collections.aursu.katello.plugins.module_utils.organization import NotFoundError, Organization
from ansible_collections.aursu.katello.plugins.module_utils.repository import LibraryRepository


class RepositorySync:
    """Sync one Library repository; changed means its content changed."""

    ARGUMENT_SPEC = dict(
        KatelloApi.ARGUMENT_SPEC,
        organization=dict(type='str', required=True),
        product=dict(type='str', required=True),
        repository=dict(type='str', required=True),
        timeout=dict(type='int', default=3600),
    )

    def __init__(self, module):
        self._module = module

    def run(self):
        params = self._module.params
        api = KatelloApi.from_module(self._module)
        try:
            organization = Organization.find(api, params['organization'])
            before = LibraryRepository.find(api, organization, params['product'], params['repository'])
            if self._module.check_mode:
                self._exit(True, before, before, '')
            task = before.sync(api, params['timeout'])
            after = before.reread(api)
        except (KatelloApiError, ForemanTaskError, NotFoundError) as error:
            self._module.fail_json(msg=str(error))
        self._exit(after.version_href != before.version_href, before, after, task.task_id)

    def _exit(self, changed, before, after, task_id):
        self._module.exit_json(changed=changed, repository_id=before.repository_id, task_id=task_id,
                               version_before=before.version_href, version_after=after.version_href)


def main():
    RepositorySync(AnsibleModule(argument_spec=RepositorySync.ARGUMENT_SPEC, supports_check_mode=True)).run()


if __name__ == '__main__':
    main()
