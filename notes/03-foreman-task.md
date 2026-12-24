# 03 — `ForemanTask`: waiting for a task and judging its result

## What

`plugins/module_utils/foreman_task.py`:

| Name | Purpose |
|---|---|
| `ForemanTask` | frozen record of one task as last read: id, label, state, result, humanized output and errors |
| `ForemanTask.read(api, task_id)` | one `GET /foreman_tasks/api/tasks/:id` |
| `ForemanTask.wait(api, task_id, timeout)` | polls every `POLL_SECONDS` (5) until the task is finished; returns it only when the result is `success` |
| `ForemanTaskError` | a task that finished with any other result, or did not finish before the timeout |

## Why

Sync, publish and incremental update answer at once with a task, and the work
happens afterwards. A module that returned at that point would report a
change that may still fail. Every changing module waits for its task and
fails with the task's own error text.

## How

- Finished means state `stopped` or `paused`. `paused` is a task that hit an
  error and waits for someone to resume or cancel it: waiting longer cannot
  change it, so it ends the wait and fails.
- **Only `success` passes.** `warning` fails too: on a Katello sync it is what
  a feed that cannot be reached looks like ("404 Not Found" upstream, or a
  timeout), with the repository left as it was. Treating it as success would
  report a sync that brought nothing.
- The error message is `<label> <id>: <state>/<result>: <errors>`, the
  humanized errors joined; the humanized output when there are no errors.
- The record is read whole each time and built complete (`frozen`); the wait
  loop replaces it, it never mutates it.

## Rejected alternatives

- **Accept `warning`** (the result is "partly done"): for the operations in
  this collection a partial result is a failure the operator must see.
- **A separate waiter class**: waiting is about the task and nothing else;
  a classmethod on the record keeps it where the state is.
- **An injected clock and sleeper**: `POLL_SECONDS` as a class attribute is
  enough to test the loop fast; `time.monotonic` is immune to clock changes.

## Verification

2026-12-23, production Foreman 3.19, GET only, in the
`rockylinux:10.3.20261112.0-ansible` image:

1. a finished sync task (`success`): returned at once;
2. a finished sync task with result `warning` (feed answered 404): refused,
   message carries "404, message='Not Found', url='http://mirror.centos.org/…'";
3. replayed states `planning, running, running`, then the real record:
   4 reads, returns `stopped/success`;
4. a task that stays `running`, timeout 0.05 s: refused, "still running after 0.05 s";
5. a `paused/error` record: refused at the first read.

Cases 3–5 use a stand-in for `KatelloApi` that replays states; they become
unit tests with the test suite.
