#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""The emergency alerts on 840 (tools/alerts.py, docs/alerts.md): python3 tools/test_alerts.py. How the page plays one is
tools/test_playback.js's.

1. The copy, alerts/*.md, reads whole and keeps its rules, and copy that breaks one is caught: a warning without its year,
   or on another day; a test that doesn't say it is one; a test on the wrong station for its month; one on the hour.
2. The air: each alert is on its own station while that has 840, from its first second to its last, with the top of the
   hour and its legal ID clear of it, and no other alert.
3. The recordings: each alert has one, of its copy as it stands, the very file that was measured and heard, with none of
   an alert's real tones in it, no longer than an alert may be. What a recognizer heard otherwise in it is kept with it.
4. What measures the tones knows them: made here, in memory, both kinds are far past what a recording may have.
5. The page's list: the alerts near the day it's built, in order; one whose copy has changed since it was recorded, or
   whose file isn't the one recorded, isn't on it.
6. The computer's words: times and years as they're said.
"""
import datetime, hashlib, itertools, json, os, pathlib, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tools'))
import alerts  # noqa: E402

fail = 0


def check(ok, msg):
    global fail
    if not ok:
        fail += 1
        print('FAIL', msg)


# 1. The copy
found, bad = alerts.every()
check(found and not bad, f'the copy: {bad}')
TEST = f"""## test
airs: 2027-01-13 10:18
title: Monthly test

announcer: This is KOTW, Ottumwa, with a test. {alerts.ONLY}
bells
announcer: {alerts.DONE}
"""
WARNING = """## 1999-04-08
airs: 2027-04-08 18:17
title: Tornado warning of 1999, Wapello County, Iowa
link: https://mesonet.agron.iastate.edu/wx/afos/

bells
announcer: This is KOTW, Ottumwa. It's Thursday, April eighth, nineteen ninety-nine.
computer: A tornado warning, until 6:50 PM, Thursday, April 8th, 1999. Go to the basement.
bells 2
announcer: That was the warning of April eighth, nineteen ninety-nine.
"""


def read(copy):
    with tempfile.TemporaryDirectory() as t:
        p = os.path.join(t, 'kotw.md')
        pathlib.Path(p).write_text(copy, encoding='utf-8')
        return alerts.read('kotw', p)[1]


for copy in (TEST, WARNING, WARNING.replace('2027-04-08 18:17', 'none')):  # the last, kept off the air
    check(read(copy) == [], f'copy as it should be: {read(copy)}')
for copy, old, new, want in [
    (TEST, alerts.ONLY, 'Stand by.', 'begins with'), (TEST, alerts.DONE, 'Thank you.', 'ends with'), (TEST, '10:18', '10:00', 'on the hour'), (TEST, 'KOTW, Ottumwa', 'radio', 'name the station'),
    (TEST, 'airs: 2027-01-13 10:18\n', '', 'needs its times'), (TEST, 'bells\n', '', 'bells'), (TEST, 'bells\n', 'bells\ncomputer: A flood.\n', "computer's voice"), (TEST, 'bells\n', 'buzz\n', 'not a line'),
    (WARNING, '2027-04-08', '2027-04-09', 'it airs once'), (WARNING, '2027-04-08', '2028-04-08', 'it airs once'), (WARNING, '18:17', '18:17, 2027-04-08 18:40', 'it airs once'), (WARNING, '1999. Go', '. Go', 'with the year'), (WARNING, 'of 1999', 'now', 'title'),
    (WARNING, 'of April eighth, nineteen ninety-nine', 'you just heard', 'before and after'), (WARNING, "It's Thursday, April eighth, nineteen ninety-nine.", 'Stand by.', 'before and after'), (WARNING, '## 1999-04-08', '## tornado', 'its name is'),
]:
    assert old in copy, old
    got = read(copy.replace(old, new))
    check(any(want in x for x in got), f'"{new or old}" should be caught ({want}): {got}')

# 2. The air
airs = sorted((int(t.timestamp()), key, a['id']) for key, a, _ in found for t in a['airs'])
js = """const { STATIONS, holds } = require('./src/engine.js');
console.log(JSON.stringify(JSON.parse(process.argv[1]).map(([at, key]) => { const S = STATIONS.find((x) => x.key === key); return holds(S, at) && holds(S, at + %d); })));""" % alerts.MOST
r = subprocess.run(['node', '-e', js, json.dumps(airs)], cwd=ROOT, capture_output=True, text=True, check=True)
for (at, key, name), on in zip(airs, json.loads(r.stdout), strict=True):
    check(on, f'{name}: {key} hasn\'t 840 then ({datetime.datetime.fromtimestamp(at, alerts.CENTRAL):%Y-%m-%d %H:%M} Central)')
    check(at % 3600 >= 30 and at % 3600 + alerts.MOST <= 3570, f'{name}: too near the top of the hour, where the legal ID is')
check(all(b[0] - a[0] > 3600 for a, b in itertools.pairwise(airs)), 'two alerts within an hour')

# 3. The recordings
have, who = alerts.manifest(), alerts.voices()
for key, a, say in found:
    e = alerts.recorded(a, say, who[key]['voice'], have)
    check(e, f"{a['id']}: no recording of its copy as it stands. A push of alerts/{key}.md to a branch records it (.github/workflows/alerts.yml); docs/alerts.md")
    if e:
        check(alerts.file_hash(os.path.join(alerts.AUDIO, e['file'])) == e['sha256'], f"{e['file']}: not the file that was measured and heard")
        check(e['end'] <= alerts.MOST and all(x <= y for x, y in zip(e['tones'], alerts.TONES, strict=True)), f"{a['id']}: {e['end']} s, tones {e['tones']}")
        check('off' in e, f"{a['id']}: not heard against its copy yet")
check(set(have) <= {a['id'] for _, a, _ in found} and {f for f in os.listdir(alerts.AUDIO) if f != 'manifest.json'} == {e['file'] for e in have.values()}, 'audio/alerts/: a recording no alert has, or one missing')

# 4. The tones: the buzz, and data bursts of nothing, as numbers that are never made a sound
try:
    import numpy as np
except ImportError:
    np = None
    check(os.environ.get('GITHUB_EVENT_NAME') != 'pull_request', 'no numpy here (requirements/review.txt), so what measures the tones goes unchecked')
if np is not None:
    t, rng = np.arange(16000) / 16000, np.random.default_rng(1)
    buzz = 0.2 * (np.sin(2 * np.pi * 853 * t) + np.sin(2 * np.pi * 960 * t))
    data = 0.3 * np.sin(2 * np.pi * np.cumsum(np.where(rng.integers(0, 2, 521), 2083.3, 1562.5)[(t * 520.83).astype(int)]) / 16000)
    talk = 0.2 * np.sin(2 * np.pi * 180 * t) * (1 + np.sin(2 * np.pi * 4 * t)) + 0.05 * rng.normal(0, 1, 16000)
    got = [alerts.tones(x, 16000, np) for x in (buzz, data, talk)]
    check(got[0][0] > 1.8 * alerts.TONES[0] and got[1][1] > 1.8 * alerts.TONES[1] and all(x < y / 2 for x, y in zip(got[2], alerts.TONES, strict=True)), f'the tones measured: {got}')

# 5. The page's list
with tempfile.TemporaryDirectory() as t:
    made = {}
    for key, a, say in found:
        pathlib.Path(t, a['id'] + '.mp3').write_bytes(a['id'].encode())
        made[a['id']] = {'file': a['id'] + '.mp3', 'sha256': hashlib.sha256(a['id'].encode()).hexdigest(), 'copy': alerts.copy_hash(a, say, who[key]['voice']), 'end': 30.0}
    pathlib.Path(t, 'manifest.json').write_text(json.dumps({'alerts': made}), encoding='utf-8')
    day = datetime.datetime(2027, 4, 9, 12, tzinfo=alerts.CENTRAL)
    lists, files, waiting = alerts.on_air(day, t)
    check(not waiting and [x['at'] for x in lists['kotw']] == [int(datetime.datetime(*d, tzinfo=alerts.CENTRAL).timestamp()) for d in ((2027, 4, 8, 18, 17), (2027, 5, 12, 10, 18), (2027, 6, 4, 14, 1), (2027, 7, 14, 10, 18))], f'the list on 9 April: {lists}')
    first = lists['kotw'][0]
    check(first['d'] == 'Thursday, April 8, 1999' and '1999' in first['t'] and first['u'].startswith('https://') and first['end'] == 30.0 and first['f'].startswith('audio/alerts/kotw-1999-04-08.mp3?v=') and 'u' not in lists['kotw'][1], f'an alert on the list: {first}')
    check(files == sorted({x['f'].split('?')[0].split('/')[-1] for xs in lists.values() for x in xs}), f'the files that go with it: {files}')
    pathlib.Path(t, 'kotw-1999-04-08.mp3').write_bytes(b'another')
    made['kotw-test']['copy'] = 'older'
    pathlib.Path(t, 'manifest.json').write_text(json.dumps({'alerts': made}), encoding='utf-8')
    lists, files, waiting = alerts.on_air(day, t)
    check(waiting == ['kotw-test', 'kotw-1999-04-08'] and [x['t'][:6] for x in lists['kotw']] == ['Severe'], f'another file, and copy changed since: {waiting}, {lists}')

# 6. The computer's words
said = alerts.spoken('At 1:09, until 2:00 AM and 6:50 PM, August 27th, 1999, near Agency.', {'Agency': '[[x]]'})
check(said == 'At 1 oh 9, until 2 A M and 6 50 P M, August 27th, 19 99, near [[x]].', said)

print(f'{fail} failures' if fail else f'alerts: {len(found)}, {len(airs)} times on the air, their copy, recordings and stations as they should be')
sys.exit(1 if fail else 0)
