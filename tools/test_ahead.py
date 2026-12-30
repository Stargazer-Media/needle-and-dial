#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Tests the two checks that look weeks ahead: the nightly rehearsal (tools/rehearse.py; audit T17) with stand-ins for the
tools it calls, and the count of the weeks left of what's made by hand (tools/weeks_left.py; audit O21), with the issue
both keep (tools/watch_issue.sh) given a stand-in gh.

  python3 tools/test_ahead.py
"""
import datetime
import json
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import kotw_week as KW  # noqa: E402
import rehearse as R  # noqa: E402
import weeks_left as W  # noqa: E402
from ndlib import by_hand, date_week, week_date  # noqa: E402

fails = []


def check(what, got, want=True):
    if got != want:
        fails.append(f'{what}: {got!r}, not {want!r}')


# --- the rehearsal ---
K = date_week('2027-01-04')
check('a Saturday, 2 PM Central', f'{R.saturday(K):%Y-%m-%d %H:%M}', '2027-01-02 20:00')
check('a Monday, noon Eastern', f'{R.monday(K):%Y-%m-%d %H:%M}', '2027-01-04 17:00')
SUMMER = date_week('2027-03-15')  # the clocks change on the Sunday before
check('a Monday in summer time', f'{R.monday(SUMMER):%Y-%m-%d %H:%M}', '2027-03-15 16:00')


def tools(fails_at):
    """Stand-ins for the tools: a call fails where fails_at(what it runs, the clock's date) gives what it says."""
    calls = []

    def call(cmd, _root, clock):
        what = ' '.join(x.removeprefix('tools/') for x in cmd[1:])
        calls.append((what, f'{clock:%m-%d}'))
        out = fails_at(what, f'{clock:%m-%d}')
        return out is None, out or 'fine'
    return call, calls


def weeks(fails_at, n=3, kept=(), off_air=lambda _k, _root: []):
    call, calls = tools(fails_at)
    return R.rehearse(range(K, K + n), None, kept, call, off_air, log=lambda _s: None), calls


found, calls = weeks(lambda _w, _at: None)
check('every week passes', found, [])
check('each week drafted at its Saturday', [c for c in calls if c[0].startswith('snapshot.py')], [(f'snapshot.py --week {d}', at) for d, at in (('2027-01-04', '01-02'), ('2027-01-11', '01-09'), ('2027-01-18', '01-16'))])
check('its pins written at its Monday', [c for c in calls if c[0].startswith('pins.js')], [(f'pins.js write {d}', d[5:]) for d in ('2027-01-04', '2027-01-11', '2027-01-18')])
check('its checks at both clocks', [at for w, at in calls if w == 'test_engine.js'], ['01-02', '01-04', '01-09', '01-11', '01-16', '01-18'])
check('and the ones that go by the date, on its Monday', [at for w, at in calls if w == 'test_easter.js'], ['01-04', '01-11', '01-18'])
check('the title when all pass', R.headline(found, range(3)), 'The 3 weeks ahead draft and pass their checks')

_found, calls = weeks(lambda _w, _at: None, kept={K + 1})
check('a week main has drafted already is left as it is', [w for w, _at in calls if w.startswith('snapshot.py')], ['snapshot.py --week 2027-01-04', 'snapshot.py --week 2027-01-18'])

found, calls = weeks(lambda w, _at: 'Traceback\n  something\nValueError: no' if w == 'snapshot.py --week 2027-01-11' else None)
check('a week that will not draft ends it', [(week_date(k), when) for k, when, _ in found], [('2027-01-11', 'draft')])
check('no week after it is tried', any('2027-01-18' in w for w, _at in calls), False)
check('its title', R.headline(found, range(3)), 'The week of Monday 11 January 2027 would not draft')

found, _calls = weeks(lambda w, at: 'fine so far\nFAIL levels\nFAIL gaps\n3 failed' if w == 'test_engine.js' and at in ('01-11', '01-16', '01-18') else None)
check('a check that fails from a Monday on', [(week_date(k), when) for k, when, _ in found], [('2027-01-11', 'monday'), ('2027-01-18', 'saturday'), ('2027-01-18', 'monday')])
check('its title is the first', R.headline(found, range(3)), "From Monday 11 January 2027 main's checks fail, and nothing publishes")
text = R.report(found, range(K, K + 3), datetime.datetime(2026, 12, 29, tzinfo=datetime.timezone.utc))
check('the report has what the check said', all(x in text for x in ('FAIL levels', 'FAIL gaps', '`node tools/test_engine.js`', '## The week of 2027-01-18, checked on its Saturday')))
check('and nothing else of it', 'fine so far' in text, False)
check('a build that fails is what failed', R.checked(R.MONDAYS, None, R.monday(K), tools(lambda w, _at: 'no file' if w.startswith('build.py') else None)[0]), [(R.BUILD, ['no file'])])
check('a long list of failures is cut', R.said('\n'.join(f'FAIL {i}' for i in range(20)))[-1], 'and 14 more')
found, _calls = weeks(lambda _w, _at: None, n=1, off_air=lambda _k, _root: ['WEMP'])
check('a station with no lineup', (R.headline(found, range(1)), 'no lineup for WEMP' in R.report(found, range(K, K + 1), R.monday(K))), ('The week of Monday 4 January 2027 has a station with no lineup', True))

# --- the weeks left ---
check('no recordings, nobody has been through it', by_hand(0, 0), False)
check('three quarters read', (by_hand(3, 4), by_hand(2, 4)), (True, False))
ready = {11, 12, 13, 15}.__contains__
check('one after another, from the week after next', W.left(ready, 12), (2, 13))
check('none, with next week itself not ready', W.left(ready, 15), (0, None))
check('from a station\'s first week, when that is later', W.left(ready, 5, first=11), (3, 13))
check('its first week next: that one counts as drafted', W.left(ready, 12, first=11), (2, 13))
check('no further than asked', W.left(lambda _k: True, 5, most=8), (8, 12))

MONDAY = '2027-01-11'
seven = [(datetime.date(2027, 1, 11) + datetime.timedelta(days=i)).isoformat() for i in range(7)]
check('a week has news with its seven days', W.days_ready(set(seven))(date_week(MONDAY)))
check('and not with six', W.days_ready(set(seven[:6]))(date_week(MONDAY)), False)
dated = [(key, {'slug': slug, 'airs': [datetime.datetime.fromisoformat(f'2027-{d}T12:00-06:00') for d in days]}, {}) for key, slug, days in [('a', 'test', ('01-05', '02-23')), ('b', 'notice', ('01-06', '02-03')), ('c', '1999-01-04', ('01-04',)), ('d', 'test', ())]]
check("the alerts' dates, to the last of the station that runs out first, a warning's day and a weekly test aside", W.left(W.alerts_ready(dated), date_week('2027-01-11'), most=52), (4, date_week('2027-02-01')))
slot = lambda *files: {'p': [{'i': 'item', 'e': f'{f}|100|x|0|90'} for f in files]}  # noqa: E731
points = {f'item/{f}': {'read': True} for f in 'abc'} | {'item/d': {}}
kotw = W.talk_ready({'weeks': {MONDAY: [slot('a', 'b'), slot('b', 'c', 'd')], '2027-01-18': [slot('a', 'd'), slot('e', 'f')]}}, points)
check('KOTW: three of a week\'s four recordings read', (kotw(date_week(MONDAY)), kotw(date_week('2027-01-18')), kotw(date_week('2027-01-25'))), (True, False, False))
rows = [("KOTW's shows", 'a', 2, K + 3, None), ("WEMP's shows", 'b', 8, K + 9, 8), ("840's news", 'c', 2, K + 3, None), ("the stations' weather", 'd', 0, None, None)]
check('the title says what is short', W.headline(rows), "Weeks running out: 0 left of the stations' weather; 2 left of KOTW's shows and 840's news")
text = W.report(rows, datetime.datetime(2026, 12, 29, tzinfo=datetime.timezone.utc))
check('the list', all(x in text for x in ("- **KOTW's shows: 2 weeks, through Sunday 31 January 2027** (a)", "- WEMP's shows: 8 or more weeks", "- **The stations' weather: 0 weeks** (d)", 'Nothing stops when these run out.')))
check('nothing short', (W.headline(rows[1:2]), 'Nothing stops' in W.report(rows[1:2], R.monday(K))), ('At least 3 weeks after next week are ready, of everything made by hand', False))


def drafts(own):
    """A stand-in for tools/wemp_week.py: how many of a week's 41 programs stop at their own breaks."""
    asked = []

    def call(cmd, **_kw):
        asked.append(cmd[2])
        n = own.get(cmd[2])
        return subprocess.CompletedProcess(cmd, 0 if n is not None else 1, f'  on their own breaks, as checked: {n} of 41\n' if n is not None else 'the week: no')
    return call, asked


with tempfile.TemporaryDirectory() as tmp:
    has = sorted(json.loads((HERE.parent / 'catalog' / 'wemp.json').read_text(encoding='utf-8'))['weeks'])
    first = date_week(has[-1]) if has else date_week(W.STARTS['wemp'])  # the catalog's last, or its first
    call, asked = drafts({week_date(first): 41, week_date(first + 1): 31, week_date(first + 2): 7})
    wemp = W.wemp_ready(tmp, call)
    check('WEMP: 31 of 41 programs, then 7, then a week that will not draft', [wemp(first + i) for i in range(4)], [True, True, False, False])
    check('each week drafted once, in order', asked, [week_date(first + i) for i in range(4)])

# --- KOTW's report says how its week stands ---
check('an empty morning, 7:35 to 10:05, less its break and three hours\' news', KW.empty(7 * 3600, 11 * 3600, [(7 * 3600, 27300), (36300, 39600)]), 36300 - 27300 - 180 - 3 * 360)
check('a full hour has nothing empty', KW.empty(7 * 3600, 8 * 3600, [(25300, 26800), (27000, 28700)]), 0)


# --- the issue ---
def issue(status, title, have=None):
    """tools/watch_issue.sh with a stand-in gh, an issue open under `have` or none: what gh was asked, but for the reading."""
    with tempfile.TemporaryDirectory() as tmp:
        d = pathlib.Path(tmp)
        (d / 'r.md').write_text('# report\n', encoding='utf-8')
        (d / 'bin').mkdir()
        gh = d / 'bin' / 'gh'
        gh.write_text('#!/usr/bin/env bash\ncase "$1 $2" in "issue list") echo "$NUM";; "issue view") echo "$HAVE";; "label create") ;; *) printf \'%s\\n\' "$*" >> "$GH_LOG";; esac\n', encoding='utf-8')
        gh.chmod(0o755)
        env = {**os.environ, 'PATH': f'{d / "bin"}:{os.environ["PATH"]}', 'GH_LOG': str(d / 'gh.log'), 'STATUS': status, 'TITLE': title, 'NUM': '7' if have else '', 'HAVE': have or ''}
        env.pop('GITHUB_RUN_ID', None)
        r = subprocess.run(['bash', str(HERE / 'watch_issue.sh'), 'rehearsal', 'about', 'r.md'], cwd=d, env=env, capture_output=True, text=True, check=False)
        return r.returncode, (d / 'gh.log').read_text(encoding='utf-8').splitlines() if (d / 'gh.log').exists() else []


check('a first finding opens it', issue('fails', 'Monday fails'), (0, ['issue create --title Monday fails --label rehearsal --body-file r.md']))
check('the same the next night: brought up to date, and nobody emailed', issue('fails', 'Monday fails', 'Monday fails'), (0, ['issue edit 7 --title Monday fails --body-file r.md']))
check('another finding: a comment too', issue('fails', 'Tuesday fails', 'Monday fails'), (0, ['issue edit 7 --title Tuesday fails --body-file r.md', 'issue comment 7 --body-file r.md']))
check('all well again: it closes', issue('ok', 'The weeks pass', 'Monday fails'), (0, ['issue comment 7 --body The weeks pass, so this issue is closing.', 'issue close 7']))
check('all well, and none open', issue('ok', 'The weeks pass'), (0, []))

for f in fails:
    print('FAIL', f)
print('TESTS OF THE WEEKS AHEAD FAILED' if fails else 'ALL TESTS OF THE WEEKS AHEAD PASSED')
sys.exit(1 if fails else 0)
