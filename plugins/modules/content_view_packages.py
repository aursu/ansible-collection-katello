#!/usr/bin/python
# -*- coding: utf-8 -*-
# Copyright (c) 2026 Alexander Ursu <alexander.ursu@gmail.com>
# MIT License (see LICENSE file or https://opensource.org/licenses/MIT)
# SPDX-License-Identifier: MIT

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

DOCUMENTATION = r'''
module: content_view_packages
short_description: Put named RPM builds into the content view version environments serve
description:
  - Ensures that the content view version served in the named lifecycle
    environments holds every package of the named builds, taken from one
    Library repository.
  - The packages the version lacks are added by a Katello incremental update
    (dependencies are not resolved), which creates a new minor version and
    promotes it to exactly the named environments. No other repository of the
    view changes.
  - Refuses when the environments serve different versions, when the view is
    composite, or when a build is not in the Library repository.
  - After the update every added package must be present in every named
    environment, or the module fails.
  - Only adds. A build deleted upstream leaves the view only by a publish.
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
    description: Content view name, exact; must not be composite.
    type: str
    required: true
  lifecycle_environments:
    description: Environments that get the new version; all must serve the same version now.
    type: list
    elements: str
    required: true
  product:
    description: Product of the Library repository the builds come from.
    type: str
    required: true
  repository:
    description: Library repository the builds come from.
    type: str
    required: true
  builds:
    description: Source NVRs, for example C(httpd-2.4.71-8.el9) for C(httpd-2.4.71-8.el9.src.rpm).
    type: list
    elements: str
    required: true
  description:
    description: Description of the new version. Default names the builds.
    type: str
  timeout:
    description:
      - Seconds to wait for the incremental update task.
      - The first incremental update after a publish copies every repository of the view.
    type: int
    default: 7200
author:
  - Alexander Ursu (@aursu)
'''

EXAMPLES = r'''
- name: Ship one build to Live, nothing else
  aursu.katello.content_view_packages:
    organization: Example
    content_view: Example_EL9
    lifecycle_environments: [Live]
    product: Example
    repository: ExampleLocal_EL9
    builds: [httpd-2.4.71-8.el9]
'''

RETURN = r'''
version_before:
  description: Version the environments served before.
  type: str
  returned: always
version_after:
  description: Version they serve after; equals version_before when nothing was added or in check mode.
  type: str
  returned: always
added:
  description: NVRAs added (in check mode, that would be added).
  type: list
  elements: str
  returned: always
task_id:
  description: The incremental update task; empty when nothing was posted.
  type: str
  returned: always
'''

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.aursu.katello.plugins.module_utils.build import Build
from ansible_collections.aursu.katello.plugins.module_utils.content_view import (
    ContentView, ContentViewVersion, LifecycleEnvironment, StateError)
from ansible_collections.aursu.katello.plugins.module_utils.foreman_task import ForemanTaskError
from ansible_collections.aursu.katello.plugins.module_utils.katello_api import KatelloApi, KatelloApiError
from ansible_collections.aursu.katello.plugins.module_utils.organization import NotFoundError, Organization
from ansible_collections.aursu.katello.plugins.module_utils.repository import LibraryRepository


class ContentViewPackages:
    """Add the missing packages of named builds to the version named environments serve."""

    ARGUMENT_SPEC = dict(
        KatelloApi.ARGUMENT_SPEC,
        organization=dict(type='str', required=True),
        content_view=dict(type='str', required=True),
        lifecycle_environments=dict(type='list', elements='str', required=True),
        product=dict(type='str', required=True),
        repository=dict(type='str', required=True),
        builds=dict(type='list', elements='str', required=True),
        description=dict(type='str'),
        timeout=dict(type='int', default=7200),
    )

    def __init__(self, module):
        self._module = module

    def run(self):
        params = self._module.params
        if not params['lifecycle_environments'] or not params['builds']:
            self._module.fail_json(msg='lifecycle_environments and builds must not be empty')
        api = KatelloApi.from_module(self._module)
        try:
            organization = Organization.find(api, params['organization'])
            view = ContentView.find(api, organization, params['content_view'])
            environments = [LifecycleEnvironment.find(api, organization, name)
                            for name in params['lifecycle_environments']]
            library = LibraryRepository.find(api, organization, params['product'], params['repository'])
            before = ContentViewVersion.served_in_all(api, view, environments)
            target = view.repository_in(api, environments[0], library)
            missing = [Build.find(api, library.repository_id, nvr).missing_from(api, target)
                       for nvr in params['builds']]
            added = sorted(nvra for build in missing for nvra in build.packages.values())
            if not added or self._module.check_mode:
                self._exit(bool(added), before, before, added, '')
            description = params['description'] or 'Incremental update: ' + ', '.join(params['builds'])
            package_ids = [package_id for build in missing for package_id in build.packages]
            task = before.incremental_update(api, environments, package_ids, description, params['timeout'])
            after = ContentViewVersion.served_in_all(api, view, environments)
            self._verify(api, view, environments, library, missing, before, after)
        except (KatelloApiError, ForemanTaskError, NotFoundError, StateError) as error:
            self._module.fail_json(msg=str(error))
        self._exit(True, before, after, added, task.task_id)

    @staticmethod
    def _verify(api, view, environments, library, missing, before, after):
        """Every added package is now published in every named environment, in a new version."""
        if after == before:
            raise StateError('{0!r}: still version {1} after the update'.format(view.name, before.version))
        for environment in environments:
            copy = view.repository_in(api, environment, library)
            absent = [nvra for build in missing for nvra in build.missing_from(api, copy).packages.values()]
            if absent:
                raise StateError('{0!r} {1} in {2!r} lacks {3}'.format(
                    view.name, after.version, environment.name, ', '.join(sorted(absent))))

    def _exit(self, changed, before, after, added, task_id):
        self._module.exit_json(changed=changed, version_before=before.version, version_after=after.version,
                               added=added, task_id=task_id)


def main():
    ContentViewPackages(AnsibleModule(argument_spec=ContentViewPackages.ARGUMENT_SPEC,
                                      supports_check_mode=True)).run()


if __name__ == '__main__':
    main()
