#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""What's new says so, in a post on Updates and in a pop-up: python3 tools/test_updates.py

The owner, 28 December 2026: "I want you to automatically create a pop-up message announcing new stations when they go live and
new major features every time one is implemented." And the day after: "any new station or major update to the site (major
enough that it would visibly alter/add functionality for users) automatically gets a post on the Updates page." So, in
src/updates.json:

1. A station that wasn't on the air by the first of those days has an update on its own first day (start, in
   src/stations.json): a post, with a pop-up that names it. The post has a picture, and at its end the way to the station
   (stations), as the owner asked on 29 December 2026: "for any post announcing a new station, include a button at the end that
   directly links to the new station."
2. An update dated that day or later has a pop-up of its own (popup), or the name of the one that speaks for it too, of
   the same day, or "major": false, for a small thing.
3. A pop-up has a post. It's in the same update, but for a feature merged in the evening, whose post is there at once and
   whose pop-up has the whole day after: that post is in the update of the day before, and gives the pop-up's name.

docs/adding-a-station.md says which is which and how to write them. tools/test_site_pages.py checks what's in a post and in
a pop-up, and tools/test_popups.js how a pop-up shows and that it fits. A pull request fails on this. On main it only warns
(tools/ci.js), as a publish shouldn't wait for an announcement.
"""
import datetime
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
RULE = '2026-12-28'  # the day of the owner's word
BEFORE = {'whodunit', 'midnight', 'rocket', 'saddle', 'jukebox', 'mission', 'laugh', 'gramophone', 'storytime', 'nocturne', 'freeform', 'tapers', 'numbers'}  # the stations on the air by then


def unsaid(entries, stations):
    """What the updates leave unsaid by the rule above, a sentence for each."""
    own, out = {e['popup']['id']: e for e in entries if isinstance(e.get('popup'), dict)}, []
    eve = lambda day: (datetime.date.fromisoformat(day) - datetime.timedelta(days=1)).isoformat()  # noqa: E731
    for s in stations:
        if s['key'] not in BEFORE:
            its = [e for e in own.values() if s['key'] in e['popup'].get('stations', []) and s.get('start', e['date']) == e['date']]
            told = [e for e in entries if 'text' in e and s['key'] in e.get('stations', []) and s.get('start', e['date']) == e['date']]
            if any('text' in e for e in its):
                if not told:
                    out.append(f"{s['call']} ({s['key']}) is a new station, and its post on its first day doesn't end with the way to it (\"stations\")")
                elif not any('picture' in e for e in told):
                    out.append(f"{s['call']} ({s['key']}) is a new station, and its post has no picture")
            else:
                out.append(f"{s['call']} ({s['key']}) is a new station, and no {'post comes with the pop-up that' if its else 'pop-up'} names it" + (f" on its first day, {s['start']}" if 'start' in s else ''))
    for e in entries:
        p = e.get('popup')
        what = f'"{e.get("title") or p["id"]}" ({e["date"]})'  # a pop-up without a post has no title but its own
        if e['date'] < RULE:
            continue
        if not p and e.get('major') is not False:
            out.append(f'{what} has no pop-up, and doesn\'t say "major": false')
        if p and 'major' in e:
            out.append(f'{what} has a pop-up and says "major" too: one or the other')
        if isinstance(p, str) and not (p in own and (own[p]['date'] == e['date'] or ('text' not in own[p] and eve(own[p]['date']) == e['date']))):
            out.append(f'{what} leaves it to the pop-up "{p}", and no update of that day has one by that name, nor has the next day one by itself')
        if isinstance(p, dict) and 'text' not in e and not any('text' in x and x.get('popup') == p['id'] and x['date'] == eve(e['date']) for x in entries):
            out.append(f'{what} is a pop-up without a post')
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


box = {'id': 'it', 'title': 'Something new', 'text': 'What it is.'}
named = {**box, 'stations': ['new']}
ends = {'stations': ['new'], 'picture': {'name': 'new', 'alt': 'Its poster.'}}
alone = lambda date=DAY, popup=box: {'date': date, 'popup': popup}  # noqa: E731
for what, entries, stations, stopped in (
        ('a station on the air before the rule', [], [old], 0),
        ('a new station that no update names', [], [new], 1),
        ('a new station without a first day of its own that no update names', [], [plain], 1),
        ('a new station whose update has no pop-up', [update(major=False)], [new], 1),
        ("a new station that a pop-up doesn't name", [update(popup=box)], [new], 1),
        ('a new station whose pop-up is a day late', [update(NEXT, popup=named, **ends)], [new], 1),
        ('a new station with its pop-up on its first day', [update(popup=named, **ends)], [new], 0),
        ('a new station without a first day of its own, with its pop-up', [update(popup=named, **ends)], [plain], 0),
        ('a new station whose post has no way to it', [update(popup=named, picture=ends['picture'])], [new], 1),
        ('a new station whose post has no picture', [update(popup=named, stations=['new'])], [new], 1),
        ("a new station whose way is in another day's post", [update(popup=named), update(NEXT, major=False, **ends)], [new], 1),
        ('a new station with a pop-up and no post', [alone(popup=named)], [new], 2),
        ('a new station whose post was the evening before', [alone(NEXT, named), update(popup='it')], [{**new, 'start': NEXT}], 1),
        ("an update that doesn't say", [update()], [old], 1),
        ('a major one without its pop-up', [update(major=True)], [old], 1),
        ('a small one', [update(major=False)], [old], 0),
        ('one with a pop-up', [update(popup=box)], [old], 0),
        ('one with a pop-up that says it is small', [update(popup=box, major=False)], [old], 1),
        ("two of a day that one's pop-up speaks for", [update(popup=box), update(popup='it')], [old], 0),
        ('one that leaves it to the pop-up of another day', [update(NEXT, popup=box), update(popup='it')], [old], 1),
        ("one that leaves it to a pop-up that isn't there", [update(popup='it')], [old], 1),
        ('a pop-up without a post', [alone()], [old], 1),
        ("a pop-up without a post beside another's", [alone(), update(popup='it')], [old], 1),
        ('one merged in the evening, with its pop-up the day after', [alone(NEXT), update(popup='it')], [old], 0),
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
    print('Every new station and every major feature has a post on Updates and a pop-up, from its first day (docs/adding-a-station.md, "Say it\'s new").')
print(f'{len(problems)} problems' if problems else 'ok: every new station and every major feature has its post and its pop-up')
sys.exit(1 if problems else 0)
