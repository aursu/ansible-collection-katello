# -*- coding: utf-8 -*-
# Copyright (c) 2026 Alexander Ursu <alexander.ursu@gmail.com>
# MIT License (see LICENSE file or https://opensource.org/licenses/MIT)
# SPDX-License-Identifier: MIT
"""A foreman-tasks task: read it, wait for it to finish, judge its result."""

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

import time
from dataclasses import dataclass
from typing import Tuple


class ForemanTaskError(Exception):
    """A task that did not succeed, or did not finish in time."""


@dataclass(frozen=True)
class ForemanTask:
    """One task as last read from the server."""

    task_id: str
    label: str
    state: str
    result: str
    output: str
    errors: Tuple[str, ...]

    # 'paused' is final too: the task stopped on an error and waits for a human.
    FINISHED_STATES = frozenset({'stopped', 'paused'})
    POLL_SECONDS = 5

    @classmethod
    def read(cls, api, task_id):
        # type: (object, str) -> ForemanTask
        record = api.get('/foreman_tasks/api/tasks/' + task_id)
        humanized = record.get('humanized') or {}
        return cls(record['id'], record.get('label') or '', record['state'], record['result'],
                   humanized.get('output') or '', tuple(humanized.get('errors') or ()))

    @classmethod
    def wait(cls, api, task_id, timeout):
        # type: (object, str, int) -> ForemanTask
        """Polls until the task finishes; returns it only if its result is 'success'."""
        deadline = time.monotonic() + timeout
        task = cls.read(api, task_id)
        while task.state not in cls.FINISHED_STATES:
            if time.monotonic() >= deadline:
                raise ForemanTaskError('{0} {1}: still {2} after {3} s'.format(
                    task.label, task.task_id, task.state, timeout))
            time.sleep(cls.POLL_SECONDS)
            task = cls.read(api, task_id)
        if task.result != 'success':
            raise ForemanTaskError('{0} {1}: {2}/{3}: {4}'.format(
                task.label, task.task_id, task.state, task.result,
                '; '.join(task.errors) or task.output))
        return task
