# -*- coding: utf-8 -*-
# Copyright (c) 2026 Alexander Ursu <alexander.ursu@gmail.com>
# MIT License (see LICENSE file or https://opensource.org/licenses/MIT)
# SPDX-License-Identifier: MIT
"""An in-memory Katello that answers the calls this collection makes, and records the POSTs."""

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

import re

LIBRARY_ID = 10
NEW = 'httpd-2.4.71-8.el9'      # in Library only
OLD = 'httpd-2.4.71-7.el9'      # in Library and in every environment
PACKAGES = {
    1: ('httpd-2.4.71-8.el9.x86_64', NEW), 2: ('mod_ssl-2.4.71-8.el9.x86_64', NEW),
    3: ('httpd-filesystem-2.4.71-8.el9.noarch', NEW),
    4: ('httpd-2.4.71-7.el9.x86_64', OLD), 5: ('mod_ssl-2.4.71-7.el9.x86_64', OLD),
}


class FakeKatello:
    """Organization Example: Library and Live serve version 2.0 of Example_EL9; its copies hold OLD only."""

    def __init__(self):
        self.environments = {1: 'Library', 2: 'Live'}
        self.served = {1: (20, '2.0'), 2: (20, '2.0')}          # environment id -> (version id, version)
        self.copies = {1: 101, 2: 102}                          # environment id -> repository id of the view's copy
        self.contents = {LIBRARY_ID: set(PACKAGES), 101: {4, 5}, 102: {4, 5}}
        self.library_version = 1
        self.composite = False
        self.sync_brings = set()        # package ids the next sync adds to Library
        self.task_result = 'success'
        self.update_drops = set()       # package ids an incremental update "forgets" (verification tests)
        self.update_bumps = True        # whether an incremental update makes a new version
        self.posts = []

    # ----- the KatelloApi interface ----------------------------------------

    def get(self, path):
        if path.startswith('/foreman_tasks/api/tasks/'):
            return {'id': path.rsplit('/', 1)[1], 'label': 'Task', 'state': 'stopped', 'result': self.task_result,
                    'humanized': {'output': '', 'errors': [] if self.task_result == 'success' else ['refused']}}
        if path == '/katello/api/repositories/{0}'.format(LIBRARY_ID):
            return self._library()
        raise AssertionError('unexpected GET ' + path)

    def get_all(self, path, **query):
        if path == '/katello/api/organizations':
            return [{'id': 1, 'name': 'Example', 'label': 'Example'}]
        if path == '/katello/api/environments':
            return [{'id': key, 'name': name} for key, name in self.environments.items()]
        if path == '/katello/api/content_views':
            return [{'id': 5, 'name': 'Example_EL9', 'composite': self.composite}]
        if path == '/katello/api/products':
            return [{'id': 7, 'name': 'Example'}] if query['name'] == 'Example' else []
        if path == '/katello/api/repositories' and query.get('library') == 'true':
            return [self._library()] if query['name'] == 'ExampleLocal_EL9' else []
        if path == '/katello/api/repositories':
            return [{'id': self.copies[query['environment_id']], 'library_instance_id': LIBRARY_ID}]
        if path == '/katello/api/content_view_versions':
            version_id, version = self.served[query['environment_id']]
            return [{'id': version_id, 'version': version}]
        if path == '/katello/api/packages':
            source = re.match(r'sourcerpm = "(.+)\.src\.rpm"$', query['search']).group(1)
            return [{'id': package_id, 'nvra': PACKAGES[package_id][0]}
                    for package_id in sorted(self.contents[query['repository_id']])
                    if PACKAGES[package_id][1] == source]
        raise AssertionError('unexpected GET ' + path)

    def post(self, path, body):
        self.posts.append((path, body))
        if path == '/katello/api/repositories/{0}/sync'.format(LIBRARY_ID):
            if self.sync_brings - self.contents[LIBRARY_ID]:
                self.contents[LIBRARY_ID] |= self.sync_brings
                self.library_version += 1
            return {'id': 'sync-task'}
        if path == '/katello/api/content_view_versions/incremental_update':
            target = body['content_view_version_environments'][0]
            added = set(body['add_content']['package_ids']) - self.update_drops
            for environment_id in target['environment_ids']:
                if self.update_bumps:
                    self.served[environment_id] = (21, '2.1')
                self.contents[self.copies[environment_id]] |= added
            return {'id': 'update-task'}
        raise AssertionError('unexpected POST ' + path)

    def _library(self):
        return {'id': LIBRARY_ID, 'name': 'ExampleLocal_EL9', 'product': {'name': 'Example'},
                'version_href': '/pulp/versions/{0}/'.format(self.library_version)}


class FakeModule:
    """Enough of AnsibleModule for the module classes: params, check_mode, exit and fail as exceptions."""

    class Exit(Exception):
        pass

    class Fail(Exception):
        pass

    def __init__(self, check_mode=False, **params):
        self.params = dict(server_url='https://katello.example', username='user', password='token',
                           validate_certs=True, timeout=30, **params)
        self.check_mode = check_mode

    def exit_json(self, **result):
        raise self.Exit(result)

    def fail_json(self, **result):
        raise self.Fail(result)
