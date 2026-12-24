# -*- coding: utf-8 -*-
# pyright: reportMissingImports=false
# pylint: disable=import-error
"""published_content_view_info against an in-memory published view."""

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

import unittest
from unittest.mock import patch

from ansible_collections.aursu.katello.plugins.module_utils.katello_api import KatelloApi
from ansible_collections.aursu.katello.plugins.modules.published_content_view_info import PublishedContentViewInfo
from ansible_collections.aursu.katello.tests.unit.fake_katello import FakeModule
from ansible_collections.aursu.katello.tests.unit.fake_publication import SERVER, FakePublication


class TestPublishedContentViewInfo(unittest.TestCase):

    def setUp(self):
        self.katello = FakePublication()
        patcher = patch.object(KatelloApi, 'from_module', return_value=self.katello)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_module(self, content_view='Example_EL9', environment='Live', activation_keys=(), check_mode=False):
        module = FakeModule(check_mode=check_mode, organization='Example', content_view=content_view,
                            lifecycle_environment=environment, activation_keys=list(activation_keys))
        try:
            PublishedContentViewInfo(module).run()
        except FakeModule.Exit as result:
            return 'exit', result.args[0]
        except FakeModule.Fail as result:
            return 'fail', result.args[0]
        raise AssertionError('the module neither exited nor failed')

    def test_the_view_and_its_repositories_as_published(self):
        outcome, result = self.run_module()
        self.assertEqual(('exit', False), (outcome, result['changed']))
        self.assertEqual({'name': 'Example', 'label': 'Example'}, result['organization'])
        self.assertEqual({'name': 'Example_EL9', 'label': 'Example_EL9', 'version': '3.0'}, result['content_view'])
        self.assertEqual({'name': 'Live', 'label': 'Live'}, result['lifecycle_environment'])
        self.assertEqual(['Rocky', 'Vendor'], [repository['product'] for repository in result['repositories']])
        self.assertEqual({
            'product': 'Rocky', 'product_label': 'Rocky', 'name': 'BaseOS_EL9', 'label': 'BaseOS_EL9',
            'content_type': 'yum', 'content_label': 'Example_Rocky_BaseOS_EL9',
            'publication_url': SERVER + '/pulp/content/Example/Live/Example_EL9/custom/Rocky/BaseOS_EL9/',
            'upstream_url': 'https://mirror.example/rocky/9/BaseOS/x86_64/os/', 'protected': False, 'gpg_key': '',
            'mirroring_policy': 'mirror_content_only', 'download_policy': 'immediate', 'rpm_count': 1500,
        }, result['repositories'][0])
        self.assertEqual((True, 'Vendor_GPG', 12), (result['repositories'][1]['protected'],
                                                    result['repositories'][1]['gpg_key'],
                                                    result['repositories'][1]['rpm_count']))

    def test_the_gpg_keys_the_repositories_name(self):
        _, result = self.run_module()
        self.assertEqual([{'name': 'Vendor_GPG', 'content': '-----BEGIN PGP PUBLIC KEY BLOCK-----'}],
                         result['gpg_keys'])

    def test_no_activation_key_unless_named(self):
        _, result = self.run_module()
        self.assertEqual([], result['activation_keys'])
        self.assertFalse([path for path in self.katello.gets if 'activation_keys' in path])

    def test_an_activation_key_with_overrides_of_the_view_only(self):
        outcome, result = self.run_module(activation_keys=['Example_EL9_Live'])
        self.assertEqual('exit', outcome)
        self.assertEqual([{
            'name': 'Example_EL9_Live', 'description': 'Live hosts', 'unlimited_hosts': True, 'max_hosts': 0,
            'release_version': '', 'service_level': '', 'host_collections': ['Live_Example'],
            'content_overrides': [
                {'product_label': 'Rocky', 'repository_label': 'BaseOS_EL9', 'enabled': True},
                {'product_label': 'Vendor', 'repository_label': 'Vendor_EL9', 'enabled': False},
            ],
            'ignored_overrides': ['Example_Other_Other_EL8'],
        }], result['activation_keys'])

    def test_an_activation_key_for_another_environment_is_refused(self):
        outcome, result = self.run_module(activation_keys=['Example_EL9_Library'])
        self.assertEqual('fail', outcome)
        self.assertIn("'Example_EL9_Library' does not register hosts to 'Example_EL9' in 'Live'", result['msg'])

    def test_unknown_names_are_refused(self):
        for content_view, environment, keys, message in (
                ('Nope', 'Live', (), "content view 'Nope'"),
                ('Example_EL9', 'Nope', (), "lifecycle environment 'Nope'"),
                ('Example_EL9', 'Live', ('Nope',), "activation key 'Nope'")):
            outcome, result = self.run_module(content_view=content_view, environment=environment,
                                              activation_keys=keys)
            self.assertEqual('fail', outcome)
            self.assertIn(message, result['msg'])
            self.assertIn(': 0 matches', result['msg'])

    def test_check_mode_reads_the_same(self):
        self.assertEqual(self.run_module(activation_keys=['Example_EL9_Live']),
                         self.run_module(activation_keys=['Example_EL9_Live'], check_mode=True))


if __name__ == '__main__':
    unittest.main()
