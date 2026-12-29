# SPDX-License-Identifier: MPL-2.0
"""What a listener downloads before anything plays (audit P10, 29 Dec 2026): python3 tools/page_weight.py

Two weights, compressed as the site sends them: the page itself (dist/index.html), and what a station needs before it can
play, which is the page, its week's file (dist/weeks/) and the station's own (dist/parts/), for the station that needs the
most. tools/build.py prints both, for the week that needs the most of those on the page. The page alone went from 147 KB to
204 in eight days of December 2026 and no check looked, so in CI this runs as a check, and each has a budget
(tools/page-budget.json), as each check's time has (tools/ci-seconds.json): over it, the run carries a warning. It never
fails: a budget is there to be raised, once someone has looked at what the weight is for.
"""
import gzip
import json
import os
import re
import sys

from ndlib import ROOT

BUDGET = ROOT / 'tools' / 'page-budget.json'


def packed(path):
    """A file's size as the site sends it, in KB."""
    return len(gzip.compress(path.read_bytes(), 9, mtime=0)) / 1000


def weigh(dist):
    """The page's weight; and of its weeks and their stations, what the one that needs the most needs, with its key and its
    week's Monday, and what the one that needs the least does."""
    page = packed(dist / 'index.html')
    listed = re.search(r'<script id="catalog" type="application/json">(.*?)</script>', (dist / 'index.html').read_text(encoding='utf-8'), re.S)
    needs = [(page + packed(dist / w['src']) + packed(dist / src), json.loads((dist / src).read_text(encoding='utf-8'))['k'], w['from'])
             for w in json.loads(listed.group(1)) for src in w.get('parts') or []]
    return {'page': page, 'most': max(needs), 'least': min(needs)}


def report(dist, budget=None):
    """The two weights in a line each, and which are over budget: [(name, the line)]."""
    w, budget = weigh(dist), budget or json.loads(BUDGET.read_text(encoding='utf-8'))
    lines = [('page', f"the page is {w['page']:.0f} KB compressed (budget {budget['page']})"),
             ('station', f"before it plays, a station needs {w['least'][0]:.0f} to {w['most'][0]:.0f} KB with the page (budget {budget['station']}): {w['most'][1]} the most, in the week of {w['most'][2]}")]
    return [x for _, x in lines], [lines[i] for i, kb in enumerate((w['page'], w['most'][0])) if kb > budget[lines[i][0]]]


if __name__ == '__main__':
    said, over = report(ROOT / 'dist')
    print('\n'.join(said))
    for _, line in over:
        note = f'{line}. Look at what the weight is for; if it is wanted, raise the budget in tools/page-budget.json'
        print(f"::warning title=The page's weight::{note}" if os.environ.get('GITHUB_ACTIONS') == 'true' else f'OVER BUDGET: {note}')
    sys.exit(0)
