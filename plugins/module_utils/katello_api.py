# -*- coding: utf-8 -*-
# Copyright (c) 2026 Alexander Ursu <alexander.ursu@gmail.com>
# MIT License (see LICENSE file or https://opensource.org/licenses/MIT)
# SPDX-License-Identifier: MIT
"""Foreman/Katello API v2 over ansible.module_utils.urls: JSON in, JSON out."""

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

import json

from ansible.module_utils.basic import env_fallback
from ansible.module_utils.six.moves.urllib.error import HTTPError
from ansible.module_utils.six.moves.urllib.parse import urlencode
from ansible.module_utils.urls import open_url


class KatelloApiError(Exception):
    """A request the server refused, with the server's own explanation."""


class KatelloApi:
    """One Foreman server, authenticated by a user name and a personal access token."""

    PAGE_SIZE = 200

    # Connection options shared by every module; the environment names match theforeman.foreman's.
    ARGUMENT_SPEC = dict(
        server_url=dict(type='str', required=True, fallback=(env_fallback, ['FOREMAN_SERVER_URL'])),
        username=dict(type='str', required=True, fallback=(env_fallback, ['FOREMAN_USERNAME'])),
        password=dict(type='str', required=True, no_log=True, fallback=(env_fallback, ['FOREMAN_PASSWORD'])),
        validate_certs=dict(type='bool', default=True, fallback=(env_fallback, ['FOREMAN_VALIDATE_CERTS'])),
    )

    @classmethod
    def from_module(cls, module):
        # type: (object) -> KatelloApi
        params = module.params
        return cls(params['server_url'], params['username'], params['password'], params['validate_certs'])

    def __init__(self, server_url, username, token, validate_certs=True, timeout=120):
        # type: (str, str, str, bool, int) -> None
        self._server_url = server_url.rstrip('/')
        self._username = username
        self._token = token
        self._validate_certs = validate_certs
        self._timeout = timeout

    def get(self, path, **params):
        # type: (str, **object) -> dict
        query = '?' + urlencode(params) if params else ''
        return self._request('GET', path + query)

    def get_all(self, path, **params):
        # type: (str, **object) -> list
        """Every page of an index call."""
        results, page = [], 1
        while True:
            data = self.get(path, per_page=self.PAGE_SIZE, page=page, **params)
            batch = data.get('results') or []
            results.extend(batch)
            if not batch or len(results) >= int(data.get('subtotal') or data.get('total') or 0):
                return results
            page += 1

    def post(self, path, body):
        # type: (str, dict) -> dict
        return self._request('POST', path, json.dumps(body))

    def _request(self, method, path, data=None):
        # type: (str, str, str) -> dict
        try:
            response = open_url(
                self._server_url + path, method=method, data=data,
                headers={'Accept': 'application/json', 'Content-Type': 'application/json'},
                url_username=self._username, url_password=self._token, force_basic_auth=True,
                validate_certs=self._validate_certs, timeout=self._timeout)
        except HTTPError as error:
            raise KatelloApiError('{0} {1}: HTTP {2} {3}'.format(
                method, path, error.code, error.read().decode('utf-8', 'replace')[:500]))
        return json.loads(response.read())
