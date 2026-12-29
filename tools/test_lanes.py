#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""The machines that listening and measuring may hold (tools/lanes.py): python3 tools/test_lanes.py

A long run's jobs are spread over the long lanes, evenly behind whatever is in them, and leave the short runs' alone; a
short run's take an idle lane, or wait in one of their own, never behind a long run's; and where GitHub doesn't say who is
in the lanes, a run's jobs are dealt out all the same. GitHub's answers come from a server of the test's own. And every
workflow whose matrix is as long as its run makes it takes a lane for each job, so none can hold every machine.
"""
import contextlib
import http.server
import io
import json
import os
import pathlib
import re
import sys
import tempfile
import threading
from collections import Counter
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import lanes  # noqa: E402
from lanes import FEW, LANES, SHORTS, deal  # noqa: E402

fails = []


def check(cond, what):
    if not cond:
        fails.append(what)
        print('FAIL', what)


# ---- The dealing, whatever the limit is set to
long, short = len(LANES), len(SHORTS)
busy = dict.fromkeys(LANES, 1)
check(long > FEW and short, 'there are lanes for a long run, and some for the short ones')
check(sorted(deal(long, {})) == sorted(LANES), 'a long run with a job for each lane, and nothing under way: one in each')
twice = Counter(deal(2 * long, {}))
check(set(twice) == set(LANES) and set(twice.values()) == {2}, f'twice as many jobs as lanes: two in each, not {twice}')
check(set(deal(long, busy)) == set(LANES), "a second long run gets in line behind the first's, one behind each, and leaves the short runs' lanes")
check(set(deal(long - 1, {LANES[4]: 3})) == set(LANES) - {LANES[4]}, 'the lane with the longest line is the last to be given another')
check(set(deal(FEW, busy)) <= set(SHORTS), "a short run, with a long one under way, takes the short runs' lanes")
check(deal(1, {**dict.fromkeys(SHORTS, 1), **busy, LANES[2]: 0}) == [LANES[2]], "a short run takes a long lane that's idle sooner than wait in its own")
check(deal(1, {**dict.fromkeys(SHORTS, 2), **busy, SHORTS[-1]: 1}) == [SHORTS[-1]], "with every lane busy, a short run waits in the shortest line of its own kind, not behind a long run's job")
many = Counter(deal(3 * short, busy, short=True))
check(set(many) == set(SHORTS) and set(many.values()) == {3}, f'a run of many jobs of some minutes each waits in the short lanes, evenly, not {many}')
check(len(set(deal(long, {}, short=True))) == long, 'and with every lane idle, each of its jobs has one to itself')
check(short == 1 or deal(1, {}, turn=1) != deal(1, {}, turn=2), "two runs planned in the same moment don't both start with the same lane")
check(deal(0, {}) == [], 'a run with nothing to do takes none')
with mock.patch.object(lanes, 'SHORTS', []):
    check(set(deal(1, busy)) <= set(LANES), "with no lanes for short runs, theirs wait in the long ones'")


# ---- Who is in the lanes, by GitHub's word, and what the workflow is told
class GitHub(http.server.BaseHTTPRequestHandler):
    runs, broken, tokens = {}, False, set()  # each run's status, and its jobs' names and statuses

    def do_GET(self):
        path, _, query = self.path.removeprefix('/repos/someone/radio/actions/runs').partition('?')
        GitHub.tokens.add(self.headers['Authorization'])
        if path:
            answer = {'jobs': [{'name': name, 'status': status} for name, status in GitHub.runs[path.split('/')[1]][1]]}
        else:
            answer = {'workflow_runs': [{'id': run} for run, (status, _) in GitHub.runs.items() if f'status={status}&' in query + '&']}
        self.send_response(500 if GitHub.broken else 200)
        self.end_headers()
        self.wfile.write(json.dumps(answer).encode())

    def log_message(self, *args):
        pass


def run(*args):
    """What the command writes down for the workflow, and what it says, with GitHub as the class above has it."""
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()) as said:
        out = pathlib.Path(tmp) / 'output'
        env = {'GITHUB_API_URL': f'http://127.0.0.1:{server.server_port}', 'GITHUB_REPOSITORY': 'someone/radio', 'GH_TOKEN': 'a-token', 'GITHUB_RUN_NUMBER': '0', 'GITHUB_OUTPUT': str(out), 'no_proxy': '*'}
        with mock.patch.dict(os.environ, env):
            lanes.main(list(args))
        text = out.read_text(encoding='utf-8') if out.exists() else ''
    told = dict(line.split('=', 1) for line in text.splitlines())
    return json.loads(told.pop('matrix', '{}')).get('include'), told, said.getvalue()


server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), GitHub)
threading.Thread(target=server.serve_forever, daemon=True).start()
parts = [f'listen_{i}' for i in range(1, long)]
GitHub.runs = {
    # One in every long lane, whether it's at work, waits for a machine or waits its turn; the first has another in line
    '1': ('in_progress', [('parts', 'completed'), *((f'survey (listen_{n}, {lane})', ('in_progress', 'queued', 'pending')[n % 3]) for n, lane in enumerate(LANES)), ('levels', 'completed')]),
    '2': ('pending', [('parts', 'completed'), (f'measure (0, {LANES[0]})', 'pending')]),
    '3': ('queued', [(f'levels ({SHORTS[0]})', 'queued'), ('build-and-test', 'queued')]),
    # A job that's done holds nothing, nor does a run that is
    '4': ('in_progress', [(f'survey (listen_1, {LANES[1]})', 'completed')]),
    '5': ('completed', [(f'survey (listen_1, {LANES[2]})', 'in_progress')]),
}
matrix, told, said = run('part', json.dumps(parts))
check(matrix is not None and [m['part'] for m in matrix] == parts and {m['lane'] for m in matrix} == set(LANES[1:]) and told == {}, f'the lanes with the shortest lines, by the names of the unfinished jobs: {matrix} {told} {said}')
check(f'listen_1: {LANES[1]}, 1 ahead of it' in said, f"the log says each job's lane, and how many are ahead of it: {said}")
check(GitHub.tokens == {'Bearer a-token'}, f'it asks with the token: {GitHub.tokens}')
matrix, told, said = run('--short', 'part', '["wemptalk_1"]', 'levels')
check(matrix == [{'part': 'wemptalk_1', 'lane': (SHORTS * 2)[1]}] and told == {'levels': (SHORTS * 3)[2]}, f"a job beside the matrix has its lane as an output of its own name: {matrix} {told} {said}")
matrix, told, said = run('--short', 'shard', '[0, 1]')
check([m['shard'] for m in matrix] == [0, 1], f'a number stays one: {matrix}')
matrix, told, said = run('part', '[]')
check(matrix == [] and told == {}, f'a run of none: {matrix} {told} {said}')
GitHub.broken = True
matrix, told, said = run('part', json.dumps([*parts, 'listen_sermons']))
check({m['lane'] for m in matrix} == set(LANES) and said.startswith('::warning'), f'GitHub not answering: dealt out all the same, with a warning: {matrix} {said}')
matrix, told, said = run('--short', 'part', json.dumps(parts))
check({m['lane'] for m in matrix} == set(SHORTS), f"and a short run's keep to their own lanes, as a long run may be in any other: {matrix} {said}")
server.shutdown()
check(run('--count')[2].strip() == str(long), 'the number of shares worth making')

# ---- The workflows: a matrix worked out by the run itself can be any size, so each of its jobs takes a lane
workflows = pathlib.Path(__file__).resolve().parent.parent / '.github' / 'workflows'
laned = set()
for f in sorted(workflows.glob('*.yml')):
    body = f.read_text(encoding='utf-8').partition('\njobs:\n')[2]
    jobs = dict(zip(*[iter(re.split(r'^  ([\w-]+):\n', body, flags=re.M)[1:])] * 2, strict=True))
    for name, what in jobs.items():
        matrix = (re.search(r'^    strategy:\n(?:      .*\n)*?      (matrix:.*\n(?:        .*\n)*)', what, re.M) or ' ' * 2)[1]
        if '${{' not in matrix:
            continue
        check(re.search(r'^    concurrency:.*\n      group: \$\{\{ matrix\.lane \}\}\n      queue: max\n', what, re.M), f"{f.name}, {name}: its matrix is as long as its run makes it, so each of its jobs needs a lane (tools/lanes.py)")
        plan = jobs.get((re.search(r'needs\.([\w-]+)\.outputs\.(?:matrix|levels)\b', matrix) or ' ' * 2)[1], '')
        check('python3 tools/lanes.py' in plan and re.search(r'^      actions: read\b', plan, re.M) and 'matrix: ${{ steps.lanes.outputs.matrix }}' in plan, f'{f.name}, {name}: its matrix comes from tools/lanes.py, in a job whose token may read the runs')
        laned.add((f.name, name))
check({('library-survey.yml', 'survey'), ('library-survey.yml', 'levels'), ('measure.yml', 'measure'), ('weather.yml', 'record')} <= laned, f'the jobs that take lanes: {sorted(laned)}')
check('--machines "$(python3 tools/lanes.py --count)"' in (workflows / 'measure.yml').read_text(encoding='utf-8'), 'a measuring run makes no more shares than it has lanes')

print(f'{len(fails)} LANES TEST FAILURES' if fails else 'ALL LANES TESTS PASSED')
sys.exit(1 if fails else 0)
