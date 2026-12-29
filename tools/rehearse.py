#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""The weeks ahead, rehearsed: each drafted as its Saturday will draft it, and checked at that Saturday's clock and at its
Monday's (audit T17, 29 Dec 2026).

A week's lineup first meets the checks when the clock reaches it: they read next week's catalog by the date (tools/ndlib.py,
head_catalog). So a fault that a coming week has lies on main unseen until the Monday before that week airs, or the Monday it
starts, and then every check fails and nothing publishes, a takedown neither. In nine days of December 2026 five such
faults were found, each by someone trying the coming Mondays by hand (audits O16 and O18, and two in the Easter work).
CI's own rehearsal (tools/test_next_week.py) goes as far as next week, and to a first week of something within five.

This goes ten weeks ahead, every night, on main (.github/workflows/rehearse.yml). In a scratch copy of the repository it
takes the weeks in order, since each picks up from the one before, and for each:

  - drafts it with the clock at 2 PM Central on the Saturday before, as the weekend job does: WEMP's and KOTW's weeks
    where their catalogs haven't them, then the snapshot; and checks it then, as that job does before it saves a draft;
  - writes its pins, and checks it again with the clock at noon Eastern on its Monday, with every quick check that goes by
    the date or reads the drafted weeks, as main's next run will.

What a check says when it fails goes into the report (dist/rehearsal.md), and the workflow keeps an issue open while there is
anything in it (tools/watch_issue.sh). It holds nothing back, and changes nothing in the repository. A week that won't draft
ends it, because the weeks after it would start from the wrong place. What it can't see is what the Archive does by
then: a file gone, or changed.

  python3 tools/rehearse.py [--weeks 10] [--report dist/rehearsal.md]     # about two and a half minutes a week

Under GitHub Actions it sets the step outputs status (ok, or fails) and title. It exits 0 once it has a report, whatever is in it.
"""
import argparse
import concurrent.futures
import datetime
import os
import pathlib
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from ndlib import ROOT, load_snapshots, week_date, week_start  # noqa: E402
from test_next_week import CHECKS, copy_tree, now_week, silent  # noqa: E402

WEEKS = 10
BUILD, *SATURDAYS = CHECKS  # the build, then what the weekend job holds its draft to
# What main's checks hold, besides, that goes by the clock or reads the drafted weeks, and takes seconds.
MONDAYS = [*SATURDAYS, ['node', 'tools/test_weather.js'], ['node', 'tools/test_holiday.js'], ['node', 'tools/test_easter.js'],
           ['python3', 'tools/test_site_pages.py'], ['python3', 'tools/test_updates.py'], ['python3', 'tools/test_promos.py']]
SAID = 6  # lines of what a failed check said, in the report


def saturday(k):
    """2 PM Central on the Saturday before week k, when the weekend job starts (docs/weekly.md)."""
    return week_start(k) - datetime.timedelta(days=2) + datetime.timedelta(hours=15)


def monday(k):
    """Noon Eastern on week k's Monday."""
    return week_start(k) + datetime.timedelta(hours=12)


def day(when, year=True):
    return f'{when:%A} {when.day} {when:%B}' + (f' {when.year}' if year else '')


def said(out):
    """What a check that failed said: its FAIL lines, or the last it printed."""
    lines = [x.strip() for x in out.splitlines() if x.strip()]
    bad = [x for x in lines if x.startswith('FAIL')] or lines[-3:]
    return [x[:300] for x in bad[:SAID]] + ([f'and {len(bad) - SAID} more'] if len(bad) > SAID else [])


def run(cmd, root, clock):
    """A command in the scratch copy with the clock at `clock`: (whether it passed, what it printed). ND_REPO is the clone the
    build fetches the newscasts through, as the copy has no .git (tools/news/store.py)."""
    p = subprocess.run(cmd, cwd=root, env=dict(os.environ, ND_REPO=str(ROOT), ND_NOW=f'{clock:%Y-%m-%dT%H:%MZ}'),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', errors='replace', check=False)
    return p.returncode == 0, p.stdout


def draft(k, root, clock, call=run):
    """Week k drafted as its Saturday will draft it: None, or what went wrong."""
    date = week_date(k)
    for cmd in (['python3', 'tools/wemp_week.py', date, '--missing'], ['python3', 'tools/kotw_week.py', date, '--missing'],
                ['python3', 'tools/snapshot.py', '--week', date]):
        ok, out = call(cmd, root, clock)
        if not ok:
            return cmd, said(out)
    return None


def checked(checks, root, clock, call=run):
    """The page built at a clock, and the checks on it, side by side: [(check, what it said), ...] for those that failed."""
    ok, out = call(BUILD, root, clock)
    if not ok:
        return [(BUILD, said(out))]
    with concurrent.futures.ThreadPoolExecutor(max_workers=os.cpu_count() or 2) as pool:
        return [(cmd, said(out)) for cmd, (ok, out) in zip(checks, pool.map(lambda c: call(c, root, clock), checks), strict=True) if not ok]


def rehearse(weeks, root, kept=(), call=run, off_air=silent, log=print):
    """Each week in turn: [(week, 'draft', 'saturday' or 'monday', [(check, what it said), ...]), ...], what failed. kept:
    the weeks past next week that main has drafted already, which stay as they are."""
    found = []
    for k in weeks:
        t = time.time()
        if k not in kept:
            wrong = draft(k, root, saturday(k), call)
            if wrong:
                found.append((k, 'draft', [wrong]))
                log(f'{week_date(k)}: would not draft')
                return found
        if gone := off_air(k, root):
            found.append((k, 'silent', [([], [f'no lineup for {", ".join(gone)}: off the air all week'])]))
        for when, clock, checks in (('saturday', saturday(k), SATURDAYS), ('monday', monday(k), MONDAYS)):
            if when == 'monday':
                call(['node', 'tools/pins.js', 'write', week_date(k)], root, clock)
            if bad := checked(checks, root, clock, call):
                found.append((k, when, bad))
        log(f'{week_date(k)}: {"fails" if any(x[0] == k for x in found) else "passes"} ({time.time() - t:.0f} s)')
    return found


def headline(found, weeks):
    """The issue's title: the first thing to go wrong, by its date, so it stays the same from night to night."""
    if not found:
        return f'The {len(weeks)} weeks ahead draft and pass their checks'
    k, when, _ = found[0]
    week = f'the week of {day(week_start(k) + datetime.timedelta(hours=12))}'
    return {'draft': f'{week[0].upper()}{week[1:]} would not draft', 'silent': f'{week[0].upper()}{week[1:]} has a station with no lineup',
            'saturday': f'{day(saturday(k), False)} would not save its draft of {week}: it fails its checks',
            'monday': f"From {day(monday(k))} main's checks fail, and nothing publishes"}[when]


def report(found, weeks, now):
    title, out = headline(found, weeks), []
    out += [f'# {title}', '', f'Rehearsed on {now:%Y-%m-%d} from `main`, the weeks of {week_date(weeks[0])} to {week_date(weeks[-1])}: each drafted as its Saturday will '
            'draft it, and checked then and at noon on its Monday (`tools/rehearse.py`; docs/workflows.md, "The weeks ahead, rehearsed").', '']
    for k, when, bad in found:
        out += [f"## The week of {week_date(k)}, " + {'draft': 'as its Saturday drafts it: it would not draft, and the weeks after it were not tried', 'silent': 'as drafted',
                                                       'saturday': 'checked on its Saturday, before the draft is saved', 'monday': 'checked on its Monday, as main will be'}[when], '']
        for cmd, lines in bad:
            out += [*([f'`{" ".join(cmd)}`', ''] if cmd else []), '```', *lines, '```', '']
    if found:
        out += ['To try a week by hand, set the clock: `ND_NOW=2027-01-25T17:00Z python3 tools/build.py --preview`, then the check with the same `ND_NOW`.', '']
    return '\n'.join(out)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--weeks', type=int, default=WEEKS)
    ap.add_argument('--report', default=str(ROOT / 'dist' / 'rehearsal.md'))
    a = ap.parse_args(argv)
    first = now_week() + 1
    weeks = list(range(first, first + a.weeks))
    with tempfile.TemporaryDirectory(prefix='rehearsal-') as tmp:
        root = pathlib.Path(tmp)
        copy_tree(root)
        (root / 'snapshots' / f'{week_date(first)}.json').unlink(missing_ok=True)  # next week afresh, as its Saturday drafts it
        found = rehearse(weeks, root, {w for w, _s in load_snapshots() if w > first}, log=lambda s: print(s, flush=True))
    title, text = headline(found, weeks), report(found, weeks, datetime.datetime.now(datetime.timezone.utc))
    out = pathlib.Path(a.report)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding='utf-8')
    print(text)
    for var, line in (('GITHUB_OUTPUT', f'status={"fails" if found else "ok"}\ntitle={title}\n'), ('GITHUB_STEP_SUMMARY', text)):
        if os.environ.get(var):
            with open(os.environ[var], 'a', encoding='utf-8') as f:
                f.write(line)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
