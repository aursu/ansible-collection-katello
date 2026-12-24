# -*- coding: utf-8 -*-
# pyright: reportMissingImports=false
# pylint: disable=import-error
"""repository_sync against the in-memory Katello."""

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

import unittest
from unittest.mock import patch

from ansible_collections.aursu.katello.plugins.module_utils.foreman_task import ForemanTask
from ansible_collections.aursu.katello.plugins.module_utils.katello_api import KatelloApi
from ansible_collections.aursu.katello.plugins.modules.repository_sync import RepositorySync
from ansible_collections.aursu.katello.tests.unit.fake_katello import FakeKatello, FakeModule

SYNC = '/katello/api/repositories/10/sync'


class TestRepositorySync(unittest.TestCase):

    def setUp(self):
        self.katello = FakeKatello()
        patcher = patch.object(KatelloApi, 'from_module', return_value=self.katello)
        patcher.start()
        self.addCleanup(patcher.stop)
        ForemanTask.POLL_SECONDS = 0

    def run_module(self, product='Example', repository='ExampleLocal_EL9', check_mode=False):
        module = FakeModule(check_mode=check_mode, organization='Example', product=product, repository=repository)
        try:
            RepositorySync(module).run()
        except FakeModule.Exit as result:
            return 'exit', result.args[0]
        except FakeModule.Fail as result:
            return 'fail', result.args[0]
        raise AssertionError('the module neither exited nor failed')

    def test_new_content_is_a_change(self):
        self.katello.sync_brings = {99}
        self.katello.contents[10] = set()
        outcome, result = self.run_module()
        self.assertEqual(('exit', True), (outcome, result['changed']))
        self.assertEqual(('/pulp/versions/1/', '/pulp/versions/2/'),
                         (result['version_before'], result['version_after']))
        self.assertEqual(('sync-task', 10), (result['task_id'], result['repository_id']))
        self.assertEqual([(SYNC, {})], self.katello.posts)

    def test_unchanged_upstream_is_no_change(self):
        outcome, result = self.run_module()
        self.assertEqual(('exit', False, 'sync-task'), (outcome, result['changed'], result['task_id']))
        self.assertEqual([(SYNC, {})], self.katello.posts)

    def test_check_mode_looks_up_and_posts_nothing(self):
        outcome, result = self.run_module(check_mode=True)
        self.assertEqual(('exit', True, ''), (outcome, result['changed'], result['task_id']))
        self.assertEqual([], self.katello.posts)

    def test_a_warning_is_a_failure(self):
        self.katello.task_result = 'warning'
        outcome, result = self.run_module()
        self.assertEqual('fail', outcome)
        self.assertIn('stopped/warning: refused', result['msg'])

    def test_unknown_names_are_refused(self):
        for product, repository, message in (('Nope', 'ExampleLocal_EL9', "product 'Nope'"),
                                             ('Example', 'Nope', "repository 'Nope'")):
            outcome, result = self.run_module(product=product, repository=repository)
            self.assertEqual('fail', outcome)
            self.assertIn(message + ' ', result['msg'])
        self.assertEqual([], self.katello.posts)


if __name__ == '__main__':
    unittest.main()
