#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""How many of GitHub's machines the listening and measuring may hold at once, on every branch together (28 Dec 2026).

GitHub runs 60 jobs at a time for the organization this repository is in, its other repositories' among them. (It ran 20
for the owner's own account, where the repository was until 29 December.) A survey's parts, a measuring run's shares and the
weather's recordings take a machine each, some for hours, and several branches start them at once. On the night of 27
December they held 16 or more of the 20 for ten hours, with merges, previews and publishes waiting behind them.

So each of those jobs runs in a lane: a concurrency group, of which GitHub runs one job at a time, whatever branch it's
from, keeping the rest in line. There are as many lanes as machines they may hold, and the others stay free.

TO CHANGE THE LIMIT, change LONG and SHORT below, and nothing else. A branch goes by its own copy of this file, so it
takes a new limit when it takes main.

  python3 tools/lanes.py [--short] part '["listen_1", "listen_2"]' [NAME...]
      deals out a run's jobs, one for each value of its matrix and one for each NAME beside it, to the lanes with the
      fewest jobs in them now. For the workflow it writes the matrix, each value with its lane, as the step's output
      "matrix", and each NAME's lane as the output of that name
  python3 tools/lanes.py --count
      how many lanes a long run has: in more shares than that, some would only wait

A workflow whose jobs take lanes deals them out in the job that plans them, whose token may also read the repository's
runs (actions: read; GH_TOKEN). Then each job's matrix has its lane:

    strategy:
      matrix: ${{ fromJSON(needs.plan.outputs.matrix) }}
    concurrency:
      group: ${{ matrix.lane }}
      queue: max

GitHub puts a job's matrix in its name ("survey (listen_1, listening-3)"), and that's how the next run knows who is in
which lane. tools/test_lanes.py tests all this, and that every workflow with a matrix of any size does so.
"""
import argparse
import collections
import concurrent.futures
import http.client
import json
import os
import re
import sys
import urllib.request

LONG = 24  # lanes for any run
SHORT = 8  # more, for short runs alone: one would wait hours in line behind a long run's job
FEW = 4  # a run of up to this many jobs is a short one, and so is one that says it is (--short: many jobs of some minutes
# each, or 840's week, which has to be ready to air)

LANES = [f'listening-{n}' for n in range(1, LONG + 1)]
SHORTS = [f'listening-short-{n}' for n in range(1, SHORT + 1)]


def deal(jobs, held, short=False, turn=0):
    """A lane for each of a run's jobs, in their order. Each goes to the lane that has the fewest, held being how many each
    has now. A short run's take whatever lane is idle, its own kind first, or get in line in one of its own kind, never
    behind a long run's; and a long run's leave the short ones' alone. turn is where to start among equals, so that two
    runs planned in the same moment don't both start with the first."""
    held = collections.Counter(held)
    any_run, short_run = (x[turn % len(x):] + x[:turn % len(x)] if x else [] for x in (LANES, SHORTS))
    dealt = []
    for _ in range(jobs):
        lanes = any_run
        if short or jobs <= FEW:
            lanes = [lane for lane in short_run + any_run if not held[lane]] or short_run or any_run
        dealt.append(min(lanes, key=lambda lane: held[lane]))
        held[dealt[-1]] += 1
    return dealt


def ask(path):
    """What GitHub says of this repository's workflow runs."""
    url = f"{os.environ.get('GITHUB_API_URL', 'https://api.github.com')}/repos/{os.environ['GITHUB_REPOSITORY']}/actions/{path}"
    req = urllib.request.Request(url, headers={'User-Agent': 'needle-and-dial', 'Accept': 'application/vnd.github+json', 'Authorization': f"Bearer {os.environ['GH_TOKEN']}"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def held_now():
    """How many jobs each lane has, the one that has its turn and those in line: the unfinished jobs, by the lane in their
    names. (GitHub can also be asked who is in a group, but it doesn't always name the one whose turn it is.)"""
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        lists = pool.map(lambda status: ask(f'runs?status={status}&per_page=100')['workflow_runs'], ('pending', 'queued', 'in_progress'))
        runs = {run['id'] for some in lists for run in some}
        jobs = [job for some in pool.map(lambda run: ask(f'runs/{run}/jobs?per_page=100')['jobs'], runs) for job in some]
    return collections.Counter(word for job in jobs if job['status'] != 'completed' for word in re.findall(r'[\w-]+', job['name']) if word in LANES + SHORTS)


def main(args):
    ap = argparse.ArgumentParser(description=__doc__.partition('\n')[0])
    ap.add_argument('--count', action='store_true', help='how many lanes a long run has')
    ap.add_argument('--short', action='store_true', help="a short run, however many jobs it has: never behind a long one's")
    ap.add_argument('key', nargs='?', help="the matrix's key")
    ap.add_argument('values', nargs='?', type=json.loads, default=[], help='and its values, a JSON list')
    ap.add_argument('names', nargs='*', help='jobs beside the matrix')
    a = ap.parse_args(args)
    if a.count:
        print(LONG)
        return
    jobs, told = [*a.values, *a.names], True
    try:
        held = held_now()
    except (OSError, http.client.HTTPException, KeyError, TypeError, ValueError) as e:  # the limit holds all the same; only the lines may be uneven
        print(f"::warning title=The lanes::GitHub didn't say who is in them ({type(e).__name__}: {e}), so this run's jobs are dealt out in turn")
        held, told = collections.Counter(LANES), False  # as if a long run were in every lane that takes one: a short run keeps to its own
    lanes = deal(len(jobs), held, a.short, int(os.environ.get('GITHUB_RUN_NUMBER') or 0))
    for job, lane in zip(jobs, lanes, strict=True):
        print(f'{job}: {lane}' + (f', {held[lane]} ahead of it' if told and held[lane] else ''))
        held[lane] += 1
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as f:
            matrix = [{a.key: value, 'lane': lane} for value, lane in zip(a.values, lanes, strict=False)]
            print('matrix=' + json.dumps({'include': matrix}), *(f'{name}={lane}' for name, lane in zip(a.names, lanes[len(matrix):], strict=True)), sep='\n', file=f)


if __name__ == '__main__':
    main(sys.argv[1:])
