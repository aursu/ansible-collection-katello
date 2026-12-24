# -*- coding: utf-8 -*-
# pyright: reportMissingImports=false
# pylint: disable=import-error
"""content_view_packages against the in-memory Katello."""

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

import unittest
from unittest.mock import patch

from ansible_collections.aursu.katello.plugins.module_utils.foreman_task import ForemanTask
from ansible_collections.aursu.katello.plugins.module_utils.katello_api import KatelloApi
from ansible_collections.aursu.katello.plugins.modules.content_view_packages import ContentViewPackages
from ansible_collections.aursu.katello.tests.unit.fake_katello import NEW, OLD, FakeKatello, FakeModule

UPDATE = '/katello/api/content_view_versions/incremental_update'
NEW_NVRAS = ['httpd-2.4.71-8.el9.x86_64', 'httpd-filesystem-2.4.71-8.el9.noarch', 'mod_ssl-2.4.71-8.el9.x86_64']


class TestContentViewPackages(unittest.TestCase):

    def setUp(self):
        self.katello = FakeKatello()
        patcher = patch.object(KatelloApi, 'from_module', return_value=self.katello)
        patcher.start()
        self.addCleanup(patcher.stop)
        ForemanTask.POLL_SECONDS = 0

    def run_module(self, environments=('Library', 'Live'), builds=(NEW,), check_mode=False):
        module = FakeModule(check_mode=check_mode, organization='Example', content_view='Example_EL9',
                            lifecycle_environments=list(environments), product='Example',
                            repository='ExampleLocal_EL9', builds=list(builds), description=None)
        try:
            ContentViewPackages(module).run()
        except FakeModule.Exit as result:
            return 'exit', result.args[0]
        except FakeModule.Fail as result:
            return 'fail', result.args[0]
        raise AssertionError('the module neither exited nor failed')

    def updates(self):
        return [body for path, body in self.katello.posts if path == UPDATE]

    def test_adds_exactly_the_missing_packages_to_the_named_environments(self):
        outcome, result = self.run_module()
        self.assertEqual('exit', outcome)
        self.assertTrue(result['changed'])
        self.assertEqual(('2.0', '2.1'), (result['version_before'], result['version_after']))
        self.assertEqual(NEW_NVRAS, result['added'])
        self.assertEqual([{
            'content_view_version_environments': [{'content_view_version_id': 20, 'environment_ids': [1, 2]}],
            'add_content': {'package_ids': [1, 2, 3]},
            'resolve_dependencies': False,
            'description': 'Incremental update: ' + NEW,
        }], self.updates())

    def test_repeat_call_posts_nothing(self):
        self.run_module()
        outcome, result = self.run_module()
        self.assertEqual(('exit', False, []), (outcome, result['changed'], result['added']))
        self.assertEqual(1, len(self.updates()))

    def test_build_already_served_posts_nothing(self):
        outcome, result = self.run_module(builds=(OLD,))
        self.assertEqual(('exit', False, '2.0', '2.0'),
                         (outcome, result['changed'], result['version_before'], result['version_after']))
        self.assertEqual([], self.updates())

    def test_check_mode_lists_and_posts_nothing(self):
        outcome, result = self.run_module(check_mode=True)
        self.assertEqual(('exit', True, NEW_NVRAS), (outcome, result['changed'], result['added']))
        self.assertEqual(('2.0', '2.0', ''), (result['version_before'], result['version_after'], result['task_id']))
        self.assertEqual([], self.katello.posts)

    def test_refuses_environments_serving_different_versions(self):
        self.katello.served[2] = (19, '1.0')
        outcome, result = self.run_module()
        self.assertEqual('fail', outcome)
        self.assertIn('Library 2.0, Live 1.0', result['msg'])
        self.assertEqual([], self.katello.posts)

    def test_refuses_a_build_not_in_library(self):
        outcome, result = self.run_module(builds=('httpd-9.9.9-1.el9',))
        self.assertEqual('fail', outcome)
        self.assertIn("build 'httpd-9.9.9-1.el9': no packages", result['msg'])

    def test_refuses_a_composite_view(self):
        self.katello.composite = True
        outcome, result = self.run_module()
        self.assertEqual('fail', outcome)
        self.assertIn('not composite', result['msg'])

    def test_refuses_empty_lists(self):
        for environments, builds in (((), (NEW,)), (('Live',), ())):
            outcome, result = self.run_module(environments=environments, builds=builds)
            self.assertEqual(('fail', 'lifecycle_environments and builds must not be empty'),
                             (outcome, result['msg']))
        self.assertEqual([], self.katello.posts)

    def test_fails_when_a_package_is_absent_after_the_update(self):
        self.katello.update_drops = {3}
        outcome, result = self.run_module()
        self.assertEqual('fail', outcome)
        self.assertIn('lacks httpd-filesystem-2.4.71-8.el9.noarch', result['msg'])

    def test_fails_when_the_version_did_not_change(self):
        self.katello.update_bumps = False
        outcome, result = self.run_module()
        self.assertEqual('fail', outcome)
        self.assertIn('still version 2.0 after the update', result['msg'])

    def test_fails_when_the_task_does_not_succeed(self):
        self.katello.task_result = 'warning'
        outcome, result = self.run_module()
        self.assertEqual('fail', outcome)
        self.assertIn('stopped/warning: refused', result['msg'])


if __name__ == '__main__':
    unittest.main()
