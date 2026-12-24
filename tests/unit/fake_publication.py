# -*- coding: utf-8 -*-
# Copyright (c) 2026 Alexander Ursu <alexander.ursu@gmail.com>
# MIT License (see LICENSE file or https://opensource.org/licenses/MIT)
# SPDX-License-Identifier: MIT
"""An in-memory Katello serving one published content view: what published_content_view_info reads."""

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

SERVER = 'https://katello.example'


class FakePublication:
    """Example_EL9 version 3.0 in Live: Rocky/BaseOS_EL9 (open) and Vendor/Vendor_EL9 (protected, GPG key)."""

    def __init__(self):
        self.repositories = {
            201: self._repository(201, 7, 'Rocky', 'BaseOS_EL9', unprotected=True, gpg_key=None, rpms=1500,
                                  url='https://mirror.example/rocky/9/BaseOS/x86_64/os/'),
            202: self._repository(202, 8, 'Vendor', 'Vendor_EL9', unprotected=False, gpg_key=(60, 'Vendor_GPG'),
                                  rpms=12, url='https://vendor.example/el9/'),
        }
        self.activation_keys = {
            40: {'id': 40, 'name': 'Example_EL9_Live', 'description': 'Live hosts', 'unlimited_hosts': True,
                 'max_hosts': None, 'release_version': '', 'service_level': None,
                 'content_view_environments': [{'content_view': {'id': 5}, 'lifecycle_environment': {'id': 2}}],
                 'host_collections': [{'id': 1, 'name': 'Live_Example'}]},
            41: {'id': 41, 'name': 'Example_EL9_Library', 'description': '', 'unlimited_hosts': True,
                 'content_view_environments': [{'content_view': {'id': 5}, 'lifecycle_environment': {'id': 1}}],
                 'host_collections': []},
        }
        self.product_content = {
            40: [{'content': {'label': 'Example_Rocky_BaseOS_EL9'}, 'enabled_content_override': True},
                 {'content': {'label': 'Example_Vendor_Vendor_EL9'}, 'enabled_content_override': False},
                 {'content': {'label': 'Example_Other_Other_EL8'}, 'enabled_content_override': True},
                 {'content': {'label': 'Example_Rocky_AppStream_EL9'}, 'enabled_content_override': None}],
        }
        self.gets = []

    # ----- the KatelloApi interface (GET only: a POST is a test failure) ------

    def get(self, path):
        self.gets.append(path)
        kind, _, key = path.rpartition('/')
        if kind == '/katello/api/repositories':
            return self.repositories[int(key)]
        if kind == '/katello/api/products':
            return {'id': int(key), 'label': {7: 'Rocky', 8: 'Vendor'}[int(key)]}
        if kind == '/katello/api/content_credentials':
            return {'id': int(key), 'name': 'Vendor_GPG', 'content': '-----BEGIN PGP PUBLIC KEY BLOCK-----'}
        if kind == '/katello/api/activation_keys':
            return self.activation_keys[int(key)]
        raise AssertionError('unexpected GET ' + path)

    def get_all(self, path, **query):
        self.gets.append(path)
        if path == '/katello/api/organizations':
            return [{'id': 1, 'name': 'Example', 'label': 'Example'}]
        if path == '/katello/api/environments':
            return [{'id': 1, 'name': 'Library', 'label': 'Library'}, {'id': 2, 'name': 'Live', 'label': 'Live'}]
        if path == '/katello/api/content_views':
            return [{'id': 5, 'name': 'Example_EL9', 'label': 'Example_EL9', 'composite': False}]
        if path == '/katello/api/content_view_versions':
            return [{'id': 30, 'version': '3.0'}]
        if path == '/katello/api/repositories':
            assert (query['content_view_id'], query['environment_id']) == (5, 2), query
            return [{'id': key} for key in (202, 201)]
        if path == '/katello/api/content_credentials':
            return [{'id': 60, 'name': 'Vendor_GPG'}]
        if path == '/katello/api/activation_keys':
            return [record for record in self.activation_keys.values() if record['name'] == query['name']]
        if path.startswith('/katello/api/activation_keys/') and path.endswith('/product_content'):
            assert query['content_access_mode_all'] == 'true', query
            return self.product_content.get(int(path.split('/')[4]), [])
        raise AssertionError('unexpected GET ' + path)

    def post(self, path, body):
        raise AssertionError('unexpected POST ' + path)

    @staticmethod
    def _repository(repository_id, product_id, product, name, unprotected, gpg_key, rpms, url):
        return {
            'id': repository_id, 'name': name, 'label': name, 'content_type': 'yum',
            'product': {'id': product_id, 'name': product},
            'content_label': 'Example_{0}_{1}'.format(product, name),
            'full_path': '{0}/pulp/content/Example/Live/Example_EL9/custom/{1}/{2}/'.format(SERVER, product, name),
            'url': url, 'unprotected': unprotected,
            'gpg_key': {'id': gpg_key[0], 'name': gpg_key[1]} if gpg_key else {'id': None, 'name': None},
            'mirroring_policy': 'mirror_content_only', 'download_policy': 'immediate',
            'content_counts': {'rpm': rpms, 'erratum': 0},
        }
