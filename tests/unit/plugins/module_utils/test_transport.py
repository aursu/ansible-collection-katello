# -*- coding: utf-8 -*-
# pyright: reportMissingImports=false
# pylint: disable=import-error
"""KatelloApi (paging, errors, request shape) and ForemanTask (waiting, judging)."""

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

import io
import json
import unittest
from unittest.mock import patch

from ansible.module_utils.six.moves.urllib.error import HTTPError
from ansible.module_utils.six.moves.urllib.parse import parse_qs, urlsplit
from ansible_collections.aursu.katello.plugins.module_utils import katello_api
from ansible_collections.aursu.katello.plugins.module_utils.foreman_task import ForemanTask, ForemanTaskError
from ansible_collections.aursu.katello.plugins.module_utils.katello_api import KatelloApi, KatelloApiError


class Response:
    def __init__(self, data):
        self._body = json.dumps(data).encode()

    def read(self):
        return self._body


class TestKatelloApi(unittest.TestCase):

    def setUp(self):
        self.api = KatelloApi('https://katello.example/', 'user', 'token')

    def test_get_all_reads_every_page_and_stops_at_subtotal(self):
        pages = {1: [1, 2], 2: [3, 4], 3: [5]}
        calls = []

        def fake_open_url(url, **kwargs):
            calls.append(url)
            page = int(parse_qs(urlsplit(url).query)['page'][0])
            return Response({'results': [{'id': i} for i in pages[page]], 'subtotal': 5, 'total': 9})

        self.api.PAGE_SIZE = 2
        with patch.object(katello_api, 'open_url', side_effect=fake_open_url):
            records = self.api.get_all('/katello/api/repositories', organization_id=8)
        self.assertEqual([1, 2, 3, 4, 5], [record['id'] for record in records])
        self.assertEqual(3, len(calls))
        self.assertTrue(calls[0].startswith('https://katello.example/katello/api/repositories?'))

    def test_post_sends_json_with_basic_auth(self):
        with patch.object(katello_api, 'open_url', return_value=Response({'id': 't'})) as opened:
            self.assertEqual({'id': 't'}, self.api.post('/x', {'a': [1]}))
        kwargs = opened.call_args.kwargs
        self.assertEqual(('POST', '{"a": [1]}', 'user', 'token', True),
                         (kwargs['method'], kwargs['data'], kwargs['url_username'], kwargs['url_password'],
                          kwargs['force_basic_auth']))
        self.assertTrue(kwargs['validate_certs'])

    def test_http_error_carries_the_server_message(self):
        error = HTTPError('https://katello.example/x', 404, 'Not Found', {},
                          io.BytesIO(b'{"displayMessage":"Could not find repository"}'))
        with patch.object(katello_api, 'open_url', side_effect=error):
            with self.assertRaises(KatelloApiError) as caught:
                self.api.get('/katello/api/repositories/1')
        self.assertIn('GET /katello/api/repositories/1: HTTP 404', str(caught.exception))
        self.assertIn('Could not find repository', str(caught.exception))


class Replay:
    """Answers task reads with recorded states, then a final record."""

    def __init__(self, states, final_state='stopped', result='success', errors=()):
        self.states = list(states)
        self.final = {'id': 't', 'label': 'Sync', 'state': final_state, 'result': result,
                      'humanized': {'output': 'out', 'errors': list(errors)}}
        self.reads = 0

    def get(self, path):
        self.reads += 1
        if self.states:
            return dict(self.final, state=self.states.pop(0), result='pending')
        return self.final


class TestForemanTask(unittest.TestCase):

    def setUp(self):
        ForemanTask.POLL_SECONDS = 0

    def test_polls_until_stopped(self):
        api = Replay(['planning', 'running', 'running'])
        task = ForemanTask.wait(api, 't', timeout=30)
        self.assertEqual(('stopped', 'success', 4), (task.state, task.result, api.reads))

    def test_warning_is_refused_with_its_errors(self):
        with self.assertRaises(ForemanTaskError) as caught:
            ForemanTask.wait(Replay([], result='warning', errors=['404 upstream']), 't', timeout=30)
        self.assertEqual('Sync t: stopped/warning: 404 upstream', str(caught.exception))

    def test_paused_ends_the_wait(self):
        api = Replay([], final_state='paused', result='error')
        with self.assertRaises(ForemanTaskError) as caught:
            ForemanTask.wait(api, 't', timeout=30)
        self.assertEqual((1, 'Sync t: paused/error: out'), (api.reads, str(caught.exception)))

    def test_timeout(self):
        with self.assertRaises(ForemanTaskError) as caught:
            ForemanTask.wait(Replay(['running'] * 10000), 't', timeout=0.01)
        self.assertIn('still running after 0.01 s', str(caught.exception))


if __name__ == '__main__':
    unittest.main()
