#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""What's new says so in a pop-up: python3 tools/test_updates.py

Matt, 28 December 2026: "I want you to automatically create a pop-up message announcing new stations when they go live and
new major features every time one is implemented." So, in src/updates.json:

1. A station that wasn't on the air by that day has a pop-up that names it, on its first day (start, in
   src/stations.json).
2. An update dated that day or later has a pop-up of its own (popup), or the name of the one that speaks for it too, of
   the same day, or "major": false, for a small thing.

docs/adding-a-station.md says which is which and how to write one. tools/test_site_pages.py checks what's in a pop-up, and
tools/test_popups.js how it shows and that it fits. A pull request fails on this. On main it only warns (tools/ci.js), as a
publish shouldn't wait for an announcement.
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
RULE = '2026-12-28'  # the day of Matt's word
BEFORE = {'whodunit', 'midnight', 'rocket', 'saddle', 'jukebox', 'mission', 'laugh', 'gramophone', 'storytime', 'nocturne', 'freeform', 'tapers', 'numbers'}  # the stations on the air by then


def unsaid(entries, stations):
    """What the updates leave unsaid by the rule above, a sentence for each."""
    own, out = {e['popup']['id']: e for e in entries if isinstance(e.get('popup'), dict)}, []
    for s in stations:
        if s['key'] not in BEFORE:
            days = [e['date'] for e in own.values() if s['key'] in e['popup'].get('stations', [])]
            if not days or s.get('start', days[0]) not in days:
                out.append(f"{s['call']} ({s['key']}) is a new station, and no pop-up names it" + (f" on its first day, {s['start']}" if 'start' in s else ''))
    for e in entries:
        p = e.get('popup')
        what = f'"{e.get("title") or p["id"]}" ({e["date"]})'  # a pop-up without a post has no title but its own
        if e['date'] < RULE:
            continue
        if not p and e.get('major') is not False:
            out.append(f'{what} has no pop-up, and doesn\'t say "major": false')
        if p and 'major' in e:
            out.append(f'{what} has a pop-up and says "major" too: one or the other')
        if isinstance(p, str) and own.get(p, {}).get('date') != e['date']:
            out.append(f'{what} leaves it to the pop-up "{p}", and no update of that day has one by that name')
    return out


problems = []


def check(ok, what):
    if not ok:
        problems.append(what)


# The rule, on made-up updates and stations: what it lets by, and what it stops
DAY, NEXT = '2027-05-03', '2027-05-04'
new, plain, old = {'key': 'new', 'call': 'WNEW', 'start': DAY}, {'key': 'new', 'call': 'WNEW'}, {'key': 'whodunit', 'call': 'WHOX'}


def update(date=DAY, **more):
    return {'date': date, 'title': 'Something new', 'text': 'What it is.', **more}


box = {'id': 'it', 'text': 'What it is.'}
named = {**box, 'stations': ['new']}
for what, entries, stations, stopped in (
        ('a station on the air before the rule', [], [old], 0),
        ('a new station that no update names', [], [new], 1),
        ('a new station without a first day of its own that no update names', [], [plain], 1),
        ('a new station whose update has no pop-up', [update(major=False)], [new], 1),
        ("a new station that a pop-up doesn't name", [update(popup=box)], [new], 1),
        ('a new station whose pop-up is a day late', [update(NEXT, popup=named)], [new], 1),
        ('a new station with its pop-up on its first day', [update(popup=named)], [new], 0),
        ('a new station without a first day of its own, with its pop-up', [update(popup=named)], [plain], 0),
        ("an update that doesn't say", [update()], [old], 1),
        ('a major one without its pop-up', [update(major=True)], [old], 1),
        ('a small one', [update(major=False)], [old], 0),
        ('one with a pop-up', [update(popup=box)], [old], 0),
        ('one with a pop-up that says it is small', [update(popup=box, major=False)], [old], 1),
        ("two of a day that one's pop-up speaks for", [update(popup=box), update(popup='it')], [old], 0),
        ('one that leaves it to the pop-up of another day', [update(NEXT, popup=box), update(popup='it')], [old], 1),
        ("one that leaves it to a pop-up that isn't there", [update(popup='it')], [old], 1),
        ('an update from before the rule', [update('2026-12-27')], [old], 0)):
    got = unsaid(entries, stations)
    check(len(got) == stopped, f"the rule: {what} should {'be stopped' if stopped else 'pass'}: {got}")

# And the site's own
read = lambda name: json.loads((ROOT / 'src' / name).read_text(encoding='utf-8'))  # noqa: E731
missing = unsaid(read('updates.json')['entries'], read('stations.json')['stations'])
problems += [f'src/updates.json: {x}' for x in missing]

for x in problems:
    print('FAIL', x)
if missing:
    print('Every new station and every major feature has a pop-up, from its first day (docs/adding-a-station.md, "Say it\'s new").')
print(f'{len(problems)} problems' if problems else 'ok: every new station and every major feature has its pop-up')
sys.exit(1 if problems else 0)
