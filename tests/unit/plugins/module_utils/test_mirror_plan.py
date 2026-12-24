# -*- coding: utf-8 -*-
# pyright: reportMissingImports=false
# pylint: disable=import-error
"""MirrorPlan and rpm_count_mismatches on a real published_content_view_info result shape."""

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

import copy
import unittest

from ansible.errors import AnsibleFilterError
from ansible_collections.aursu.katello.plugins.filter.mirror import FilterModule
from ansible_collections.aursu.katello.plugins.module_utils.mirror_plan import (
    MirrorPlan, MirrorPlanError, rpm_count_mismatches)
from ansible_collections.aursu.katello.plugins.module_utils.organization import Organization
from ansible_collections.aursu.katello.plugins.module_utils.publication import PublishedContentView
from ansible_collections.aursu.katello.tests.unit.fake_publication import SERVER, FakePublication


def published(activation_keys=('Example_EL9_Live',)):
    """What published_content_view_info returns for the fake view."""
    return PublishedContentView.read(FakePublication(), Organization(1, 'Example', 'Example'),
                                     'Example_EL9', 'Live', list(activation_keys)).as_result()


class TestMirrorPlan(unittest.TestCase):

    def setUp(self):
        self.source = published()
        self.plan = MirrorPlan(self.source, 'Target').as_dict()

    def test_products_once_each_with_the_source_labels(self):
        self.assertEqual([{'name': 'Rocky', 'label': 'Rocky'}, {'name': 'Vendor', 'label': 'Vendor'}],
                         self.plan['products'])

    def test_open_publication_feeds_the_copy_protected_one_falls_back_upstream(self):
        self.assertEqual([
            {'product': 'Rocky', 'name': 'BaseOS_EL9', 'label': 'BaseOS_EL9',
             'url': SERVER + '/pulp/content/Example/Live/Example_EL9/custom/Rocky/BaseOS_EL9/',
             'unprotected': True, 'gpg_key': ''},
            {'product': 'Vendor', 'name': 'Vendor_EL9', 'label': 'Vendor_EL9', 'url': 'https://vendor.example/el9/',
             'unprotected': False, 'gpg_key': 'Vendor_GPG'},
        ], self.plan['repositories'])

    def test_content_view_holds_every_repository(self):
        self.assertEqual([{'name': 'BaseOS_EL9', 'product': 'Rocky'}, {'name': 'Vendor_EL9', 'product': 'Vendor'}],
                         self.plan['content_view_repositories'])

    def test_activation_key_registers_to_the_copy_with_target_content_labels(self):
        self.assertEqual(['Live_Example'], self.plan['host_collections'])
        self.assertEqual([{
            'name': 'Example_EL9_Live', 'description': 'Live hosts',
            'content_view_environments': ['Live/Example_EL9'], 'host_collections': ['Live_Example'],
            'unlimited_hosts': True, 'max_hosts': None, 'release_version': '', 'service_level': '',
            'content_overrides': [{'label': 'Target_Rocky_BaseOS_EL9', 'override': 'enabled'},
                                  {'label': 'Target_Vendor_Vendor_EL9', 'override': 'disabled'}],
        }], self.plan['activation_keys'])

    def test_limited_key_keeps_its_host_limit(self):
        self.source['activation_keys'][0].update(unlimited_hosts=False, max_hosts=5)
        self.assertEqual(5, MirrorPlan(self.source, 'Target').activation_keys()[0]['max_hosts'])

    def test_no_activation_keys_no_host_collections(self):
        plan = MirrorPlan(published(activation_keys=()), 'Target').as_dict()
        self.assertEqual(([], []), (plan['activation_keys'], plan['host_collections']))

    def test_refuses_what_it_cannot_copy(self):
        not_yum = copy.deepcopy(self.source)
        not_yum['repositories'][0]['content_type'] = 'docker'
        no_feed = copy.deepcopy(self.source)
        no_feed['repositories'][1]['upstream_url'] = ''
        for source, message in ((not_yum, 'only yum repositories can be mirrored: BaseOS_EL9'),
                                (no_feed, 'no upstream feed to fall back to: Vendor_EL9')):
            with self.assertRaises(MirrorPlanError) as raised:
                MirrorPlan(source, 'Target')
            self.assertIn(message, str(raised.exception))

    def test_filter_turns_refusal_into_a_filter_error(self):
        mirror_plan = FilterModule().filters()['mirror_plan']
        self.assertEqual(self.plan, mirror_plan(self.source, 'Target'))
        self.source['repositories'][0]['content_type'] = 'file'
        with self.assertRaises(AnsibleFilterError):
            mirror_plan(self.source, 'Target')


class TestRpmCountMismatches(unittest.TestCase):

    def setUp(self):
        self.source = published(activation_keys=())
        self.copy = copy.deepcopy(self.source)

    def test_equal_counts_no_mismatch(self):
        self.assertEqual([], rpm_count_mismatches(self.source, self.copy))

    def test_a_different_or_missing_copy_is_reported(self):
        self.copy['repositories'][0]['rpm_count'] = 1499
        self.assertEqual(['Rocky/BaseOS_EL9: source 1500, copy 1499'], rpm_count_mismatches(self.source, self.copy))
        self.copy['repositories'] = self.copy['repositories'][1:]
        self.assertEqual(['Rocky/BaseOS_EL9: source 1500, copy missing'],
                         rpm_count_mismatches(self.source, self.copy))

    def test_upstream_fed_repository_is_not_compared(self):
        self.copy['repositories'][1]['rpm_count'] = 99
        self.assertEqual([], rpm_count_mismatches(self.source, self.copy))

    def test_registered_as_a_filter(self):
        self.assertIs(rpm_count_mismatches, FilterModule().filters()['rpm_count_mismatches'])


if __name__ == '__main__':
    unittest.main()
