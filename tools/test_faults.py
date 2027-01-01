#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Tests how the radio's error reports are read and written up (tools/faults.py, docs/faults.md), on counts made up here.

  python3 tools/test_faults.py
"""
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import faults as F  # noqa: E402
from ndlib import ROOT, TABLE, now  # noqa: E402

fails = []


def check(what, got, want=True):
    if got != want:
        fails.append(f'{what}: {got!r}, not {want!r}')


TODAY = int(now().timestamp() // 86400)
KNOWN = F.Known()


def said(kind, what='', n=1, ago=0, browser='Safari 26', system='iPhone', build='6fab0a1'):
    return {'day': TODAY - ago, 'build': build, 'kind': kind, 'what': what, 'browser': browser, 'system': system, 'n': n}


def read(*rows):
    found, odd = F.sort(rows, TODAY, KNOWN)
    return F.to_mend(found), F.headline(found), F.report(found, odd, TODAY), odd


# --- what there is to mend, and what there isn't ---
NOTHING = "Nothing to mend has been reported by listeners' radios in 3 days"
check('no reports', read()[:2], ({}, NOTHING))
check('no reports, written up', 'Nothing at all was reported.' in read()[2])
check('one error of the page is enough', read(said('code', 'TypeError at 1834:52 in onAir'))[:2], ({'code': 1}, "Listeners' radios: 1 error in the page's script"))
check('two reports of a schedule that stays out are not', read(said('late', 'its schedule', 2))[:2], ({}, NOTHING))
check('three are', read(said('late', 'its schedule', 2), said('late', 'its schedule', ago=2, browser='Chrome 143'))[1], "Listeners' radios: 1 page that stays without its radio")
check('a browser that makes no sound at all is, at once', read(said('sound', 'start NotSupportedError'))[0], {'sound': 1})
check("one that won't play a clip isn't", read(said('sound', 'silence 4'))[0], {})
check('the Archive, a slow recording and a locked phone never are', read(said('archive', n=500), said('slow', n=500), said('locked', n=500))[:2], ({}, NOTHING))
check("what's four days old is past", read(said('code', 'TypeError at 1834:52 in onAir', ago=3))[:2], ({}, NOTHING))

# --- the same failure, whatever build and browser it came from ---
many = read(said('start', 'TypeError at 1834:52 in onAir', 3), said('start', 'TypeError at 1830:52 in onAir', ago=1, browser='Chrome 143', system='Android app', build='2a31e3b'), said('start', 'RangeError at 90:1'), said('file', 'week'))
check('three things', many[:2], ({'start': 2, 'file': 1}, "Listeners' radios: 2 errors that stop the radio from starting and 1 missing file of the site's own"))
check('an error by its function, with its lines', re.search(r'- TypeError in `onAir`: 4\. Safari 26 on iPhone \(3\), Chrome 143 on Android app \(1\); .*\. It was line 1834:52 of build `6fab0a1`, line 1830:52 of build `2a31e3b`\.', many[2]) is not None)

# --- recordings: one that the site plays is named, and nothing else is ---
S = next(s for s in TABLE['stations'] if s['key'] == 'rocket')
SHOW = next(x for x in json.loads((ROOT / 'catalog' / 'rocket.json').read_text(encoding='utf-8'))['s'] if x.get('e'))
FILE = SHOW['e'][0].split('|')[0]
played = read(said('recording', f"rocket 4 {SHOW['i']}/{FILE}", 3))
check('a recording that won\'t load', played[:2], ({'recording': 1}, "Listeners' radios: 1 recording that won't load"))
check('by its names', f"{S['name']}: `{FILE}`, of [{SHOW['i']}](https://archive.org/details/{SHOW['i']})" in played[2])
FORGED = [said('recording', 'rocket 4 buy-my-pills/here.mp3', 9), said('recording', f"rocket 4 {SHOW['i']}/@everyone look at this", 9), said('recording', f"nobody 4 {SHOW['i']}/{FILE}", 9), said('code', 'TypeError at 1:1 in buy_my_pills', 9), said('code', 'PillsError at 1:1', 9),
          said('file', 'pills', 9), said('sound', 'pills 4', 9), said('sound', 'silence pills', 9), said('sound', 'start PillsError', 9), said('pills', 'pills', 9)]
forged = read(*FORGED)
check('what the site has no such thing of is only counted', (forged[0], forged[3], 'pills' in forged[2].lower() or 'everyone' in forged[2], '90 more said' in forged[2]), ({}, 90, False, True))

# --- every kind that the program takes, and every sound that the page tells of, can be written up ---
program = (ROOT / 'listeners' / 'faults.js').read_text(encoding='utf-8')
taken = re.findall(r'^  (?=\w+: (?:PLACE|/))(.*?)(?: //.*)?$', program.split('const WHAT = {')[1].split('\n};')[0], re.M)
check("the program's kinds", sorted(re.findall(r'(\w+): (?:PLACE|/)', ' '.join(taken))), sorted(F.KINDS))
page = ''.join(p.read_text(encoding='utf-8') for p in sorted((ROOT / 'src' / 'page').glob('*.js')))
told = {(k, w) for k, w in re.findall(r"fault\('(\w+)'(?:, '([^']*)')?\)", page)}
check('what the page tells of', {k for k, _ in told} | {k for k in re.findall(r"fault\('(\w+)', `", page)} | {k for k in re.findall(r"newerBuild\('(\w+)'\)", page) if F.told('file', k, KNOWN) is None}, {'archive', 'slow', 'locked', 'sound', 'recording', 'file'})
check('each of them written up', [x for x in told if F.told(*x, KNOWN) is None], [])
kinds = set(re.findall(r"carry\([^;]*?, '(\w+)',", page)) - {'media'}
check("the page's own sounds", sorted(k for k in kinds if F.told('sound', f'{k} 4', KNOWN) is None), [])

# --- by hand, and as the workflow runs it ---
with tempfile.TemporaryDirectory(prefix='faults-') as tmp:
    file, out = pathlib.Path(tmp) / 'counts.json', pathlib.Path(tmp) / 'out'
    file.write_text(json.dumps({'days': [], 'faults': [said('code', 'TypeError at 1834:52 in onAir')]}), encoding='utf-8')
    p = subprocess.run([sys.executable, str(HERE / 'faults.py'), str(file)], env={**os.environ, 'GITHUB_OUTPUT': str(out), 'GITHUB_STEP_SUMMARY': ''}, capture_output=True, encoding='utf-8', check=False)
    check('the step outputs', (p.returncode, out.read_text(encoding='utf-8')), (0, "status=faults\ntitle=Listeners' radios: 1 error in the page's script\n"))

for f in fails:
    print('FAIL ' + f)
print(f'{len(fails)} FAILURES' if fails else 'the error reports are read and written up as they should be')
sys.exit(1 if fails else 0)
