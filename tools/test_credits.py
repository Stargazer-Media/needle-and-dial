#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""The count of who wrote what (tools/credits.py): python3 tools/test_credits.py

Counted on small histories made here, each in a folder of its own: a line is by whoever wrote it last, not by whoever
moved it, set it further in, or swapped a word in it; a commit is the model's it names, a person's when it isn't
Claude's, and nobody's when it's a bot's; every kind of file counts under its part, or not at all; each day is counted
once, as it ended in Chicago; and the work of the threads stands under the lines. A clone without its history is refused,
and so is a row of credits/threads.csv that can't be read, the repository's own among them.
"""
import collections
import contextlib
import csv
import io
import os
import pathlib
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import credits  # noqa: E402

REAL = credits.ROOT
MONDAY, TUESDAY, WEDNESDAY = '2026-12-21T18:00:00Z', '2026-12-22T18:00:00Z', '2026-12-23T18:00:00Z'
fails = []


def check(got, want, what):
    if got != want:
        fails.append(what)
        print(f'FAIL {what}: {got}, not {want}')


def git(*args, by='Claude', when=MONDAY):
    """git in the folder under test, as whoever and whenever it's asked, whatever this machine's own settings say."""
    who = {f'GIT_{role}_{what}': value for role in ('AUTHOR', 'COMMITTER') for what, value in [('NAME', by), ('EMAIL', 'nobody'), ('DATE', when)]}
    env = {**os.environ, **who, 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'}
    return subprocess.run(['git', *args], cwd=credits.ROOT, env=env, capture_output=True, text=True, check=True).stdout.strip()


@contextlib.contextmanager
def project():
    """An empty repository, which the count then reads in place of this one."""
    with tempfile.TemporaryDirectory() as tmp:
        credits.ROOT = pathlib.Path(tmp)
        git('init', '-q', '-b', 'main')
        try:
            yield credits.ROOT
        finally:
            credits.ROOT = REAL


def lines(what, n):
    """Lines like no others, long enough for git to know again somewhere else."""
    return [f'{what}, and this is number {i} of the {n} lines about it.' for i in range(1, n + 1)]


def write(files):
    for name, text in files.items():
        path = credits.ROOT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(''.join(f'{x}\n' for x in text), encoding='utf-8')


def commit(by, when, files, *more):
    """Commits files. By a model ('Opus 5.6'), which the commit then names, or by whoever else is named; gives its hash."""
    write(files)
    git('add', '-A')
    model = by[-1].isdigit()
    git('commit', '-q', '--allow-empty', '-m', 'Some work' + (f'\n\nCo-Authored-By: Claude {by} <nobody>' if model else ''), *more, by='Claude' if model else by, when=when)
    return git('rev-parse', 'HEAD')[:7]


def count():
    """The two tables as the count writes them, without their first row, and what it printed."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        credits.main()
    return *(list(csv.reader((credits.ROOT / f).read_text(encoding='utf-8').splitlines())) for f in (credits.SHARE, credits.PARTS)), out.getvalue()


def refusal(call):
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            call()
    except SystemExit as e:
        return str(e)
    return ''


# Another model writes two of ten lines anew, sets three further in, and moves five to a file of their own.
with project():
    dial = lines('The needle crosses the dial', 10)
    commit('Opus 5.5', MONDAY, {'src/page/12-dial.js': dial})
    commit('Opus 5.6', TUESDAY, {'src/page/12-dial.js': lines('The static between stations', 2) + ['    ' + x for x in dial[2:5]], 'src/page/13-knob.js': dial[5:]})
    share, parts, _ = count()
    check(parts, [['Part', 'Counted in', 'Total', 'Opus 5.5 %', 'Opus 5.6 %', 'Human %'], ['Everything', 'lines', '10', '80.0', '20.0', '0.0'],
                  ['Page', 'lines', '10', '80.0', '20.0', '0.0']], 'a line that moved, or was set further in, is by whoever wrote it')

# Whose a commit is. Claude's merges don't always name a model, and the owner merges on GitHub, where nothing does.
with project():
    commit('Opus 5.5', MONDAY, {'tools/a.py': lines('Named', 1), '.github/workflows/ci.yml': ['      - uses: actions/checkout@v6 # the only line about it']})
    commit('a-person', MONDAY, {'tools/b.py': lines('By a person', 2)})
    commit('Opus 5.6', MONDAY, {'tools/c.py': lines('Named, and later', 3)})
    commit('dependabot[bot]', MONDAY, {'.github/workflows/ci.yml': ['      - uses: actions/checkout@v7 # the only line about it']})
    commit('github-actions[bot]', MONDAY, {'tools/made.txt': lines('Made by a program', 50)})
    commit('Claude', MONDAY, {'tools/d.py': lines('By Claude, which does not say which', 4)})
    git('checkout', '-q', '-b', 'side', 'HEAD~2')
    commit('Haiku 5.5', TUESDAY, {'tools/e.py': lines('On a branch', 10)})
    git('checkout', '-q', 'main')
    git('merge', '-q', '--no-ff', '-m', 'Merge pull request #1', 'side', by='a-person', when=TUESDAY)
    merge = git('rev-parse', 'HEAD')[:7]
    share, parts, _ = count()
    check(parts[0][3:], ['Opus 5.5 %', 'Opus 5.6 %', 'Haiku 5.5 %', 'Human %'], 'a column for each model, in the order they came, and no bot')
    check(parts[2], ['Tools', 'lines', '20', '5.0', '35.0', '50.0', '10.0'], "a person's commit, one of Claude's without a model, a program's lines and a merge on GitHub")
    check(parts[3], ['Set-up', 'lines', '1', '100.0', '0.0', '0.0', '0.0'], "a version number that dependabot raised is still its writer's")
    check([row[:3] for row in share[1:]], [['2026-12-22', merge, '21'], ['2026-12-21', git('rev-parse', 'HEAD^')[:7], '11']], "a branch's work counts from the day it's merged")

# A commit that only swaps one word for another everywhere, listed as one, makes no line its own; one that isn't listed does.
for listed in (True, False):
    with project():
        commit('Opus 5.5', MONDAY, {'tools/a.py': lines('Said by the baker', 6)})
        commit('Opus 5.6', TUESDAY, {'tools/a.py': lines('Said by the owner', 6)})
        write({credits.SWAPS: ['# a word swapped', git('rev-parse', 'HEAD') if listed else '']})
        _, parts, _ = count()
        said = dict(zip(parts[0], parts[2], strict=False))
        check(said.get('Opus 5.6 %', '0.0'), '0.0' if listed else '100.0', f"a word swapped by a commit that's {'' if listed else 'not '}listed")

# Every kind of file counts under its part, or not at all.
PARTS = {
    'Schedule': ['src/engine.js', 'src/engine/01-basics.js', 'src/stations.json'],
    'Page': ['src/index.template.html', 'src/page/01-debug-log.js', 'src/updates.json', 'icons/icon.svg'],
    'Announcers': ['tools/voices/scripts.txt', 'tools/voices/840-draft.json', 'tools/jingles/jingles.json'],
    'News': ['news/2027-01-11.md', 'news/pron.txt'],
    'Tools': ['tools/build.py', 'tools/voices/package.py', 'tools/review/presets.json', 'tools/review/templates/news.html', 'tools/site_check_issue.sh'],
    'Tests': ['tools/test_engine.js', 'tools/gate_c.js', 'research/wemp/test_breaks.py'],
    'Research': ['research/archive.py', 'research/kotw/late.js', 'research/experiments/trim-clips.yml'],
    'Notes': ['README.md', 'docs/news.md', 'news/README.md', 'audio/README.md', '.github/SECURITY.md', 'research/loudness/FINDINGS.md', 'research/kotw/heard.md', 'research/library/stations-to-come.md'],
    'Set-up': ['.github/workflows/ci.yml', 'package.json', 'requirements/lint.in', '.gitignore', 'ruff.toml'],
    None: ['credits/README.md', 'credits/share.csv', 'catalog/kotw.json', 'snapshots/2026-12-21.json', 'audio/jingles/manifest.json', 'fonts/OFL-Archivo.txt', 'LICENSE', 'package-lock.json',
           'requirements/lint.txt', 'icons/share.jpg', 'icons/stations/kotw.jpg', 'src/logos/x.svg', 'tools/fixtures/chrome-break.log', '.impeccable/design.json', 'research/library/otr.md', 'research/wemp/week.md',
           'research/loudness/FINDINGS-catalog.md', 'research/kotw/points.json', 'research/mission/tapelog_djvu.txt', 'research/library/otr.json.gz'],
}
check(set(PARTS) - {None}, set(credits.ORDER), 'the parts named here are those of the table')
with project() as here:
    commit('Opus 5.6', MONDAY, {f: lines(f, 1) for names in PARTS.values() for f in names})
    (here / 'tools' / 'sound.bin').write_bytes(b'\0\n\0\n')
    first = commit('Opus 5.6', MONDAY, {})
    share, parts, said = count()
    check([(r[0], r[2]) for r in parts[2:]], [(p, str(len(PARTS[p]))) for p in credits.ORDER], "each file's one line counts under its part")
    check("isn't committed" in said, False, 'with everything committed, nothing is left to say')
    # What doesn't count makes no day of its own; what isn't committed is named.
    commit('Opus 5.6', TUESDAY, {'catalog/kotw.json': lines('Another week', 1), 'credits/threads.csv': []})
    write({'src/page/12-dial.js': lines('Not committed', 1), 'docs/news.md': lines('Changed', 1), 'catalog/wemp.json': lines('Data', 1)})
    share, _, said = count()
    check([r[:2] for r in share[1:]], [['2026-12-21', first]], 'a day on which nothing that counts changed has no row')
    check(said.splitlines()[-1], "Not in it, because it isn't committed: docs/news.md, src/page/12-dial.js.", 'it names what it left out for want of a commit')

# Each day is counted once, as it ended in Chicago: 03:26 UTC on the 22nd is still Monday the 21st there.
with project():
    commit('Opus 5.5', MONDAY, {'src/page/a.js': lines('The dial', 1)})
    mon = commit('Opus 5.6', '2026-12-22T03:26:00Z', {'src/page/b.js': lines('The knob', 1)})
    tue = commit('Sonnet 5.6', TUESDAY, {'src/page/c.js': lines('The band switch', 2)})
    share, _, said = count()
    check(share, [['Date', 'Commit', 'Lines', 'Opus 5.5 %', 'Opus 5.6 %', 'Sonnet 5.6 %', 'Human %'], ['2026-12-22', tue, '4', '25.0', '25.0', '50.0', '0.0'],
                  ['2026-12-21', mon, '2', '50.0', '50.0', '0.0', '0.0']], "each day's shares, the newest first")
    check('on each of 2 days, 2 of them counted this time' in said, True, 'both days counted')
    # Committing the count changes nothing that counts, and a new model's column has nothing in it for the days before.
    commit('github-actions[bot]', WEDNESDAY, {})
    check(count()[0], share, "the count's own commit makes no day")
    wed = commit('Haiku 5.5', WEDNESDAY, {'src/page/d.js': lines('The lamp', 4)})
    share, _, said = count()
    check(share[1:3], [['2026-12-23', wed, '8', '12.5', '12.5', '25.0', '50.0', '0.0'], ['2026-12-22', tue, '4', '25.0', '25.0', '50.0', '0.0', '0.0']], 'a new model has a column')
    check('on each of 3 days, 1 of them counted this time' in said, True, 'only the new day counted')
    # More work on a day that was counted has it counted again.
    wed = commit('Opus 5.6', '2026-12-23T19:00:00Z', {'src/page/e.js': lines('The log', 2)})
    share, _, _ = count()
    check(share[1], ['2026-12-23', wed, '10', '10.0', '30.0', '20.0', '40.0', '0.0'], 'a day that went on is counted again')
    # A day in the table is taken as it stands, until two counts are merged: then every day is counted afresh.
    table = credits.ROOT / credits.SHARE
    was = table.read_text(encoding='utf-8')
    table.write_text(was.replace(f'{mon},2,50.0', f'{mon},2,77.0'), encoding='utf-8')
    check(count()[0][3][3], '77.0', 'a day already counted is left as it is')
    table.write_text(was.replace('50.0', '77.0') + was.replace('Haiku', 'Fable'), encoding='utf-8')
    check(count()[0], share, 'with the lines of two counts in the table, every day is counted again')

# A file put back as it was is by whoever put it back, though it reads as it did two days before.
with project():
    old, new = lines('The first words', 4), lines('Better words', 4)
    commit('Opus 5.5', MONDAY, {'src/page/a.js': old, 'src/page/b.js': lines('Left alone', 4)})
    commit('Opus 5.6', TUESDAY, {'src/page/a.js': new})
    commit('Haiku 5.5', WEDNESDAY, {'src/page/a.js': old})
    commit('Haiku 5.5', '2026-12-24T18:00:00Z', {'docs/news.md': lines('More', 8)})
    check([r[2:6] for r in count()[0][1:]], [['16', '25.0', '0.0', '75.0'], ['8', '50.0', '0.0', '50.0'], ['8', '50.0', '50.0', '0.0'], ['8', '100.0', '0.0', '0.0']], 'words put back')

# The work of the threads, in tokens, stands under the lines. Nobody has measured what people did there.
HEAD = 'Thread,Model,What it did,Tokens,As of'
with project():
    commit('Opus 5.6', MONDAY, {'src/page/a.js': lines('The dial', 1)})
    write({credits.THREADS: [HEAD, 'The dial,Opus 5.6,"The dial, and the knob",600,2026-12-21', 'The audit,Fable 5.2,Read all of it and changed nothing,300,2026-12-21', 'The knob,Opus 5.6,More,100,2026-12-22']})
    _, parts, _ = count()
    check(parts, [['Part', 'Counted in', 'Total', 'Opus 5.6 %', 'Fable 5.2 %', 'Human %'], ['Everything', 'lines', '1', '100.0', '0.0', '0.0'], ['Page', 'lines', '1', '100.0', '0.0', '0.0'],
                  ['Work in the threads', 'tokens', '1000', '70.0', '30.0', '']], "an audit leaves no lines, and shows in the threads' row")
    row = 'The audit,Fable 5.2,Read all of it,300,2026-12-21'
    for slip in ['The audit,Opus 5.5,Mended it,"1,200",2026-12-21', 'The audit,Opus 5.5,Mended it', 'The audit,Opus 5.5,Mended it,12,21 Dec', row]:
        write({credits.THREADS: [HEAD, row, slip]})
        check(refusal(credits.main).endswith(slip.replace('"', '')), True, f'a row that is not as it should be stops the count: {slip}')

# A clone without its history can't say who wrote what, and says so.
with project() as here:
    commit('Opus 5.5', MONDAY, {'src/page/a.js': lines('The dial', 1)})
    commit('Opus 5.6', TUESDAY, {'src/page/b.js': lines('The knob', 1)})
    git('clone', '-q', '--depth=1', here.as_uri(), 'shallow')
    credits.ROOT = here / 'shallow'
    check('git fetch --unshallow' in refusal(credits.main), True, 'a shallow clone is refused, with what to do about it')

check([credits.percent(*x) for x in [(0, 0), (0, 9), (1, 9999), (9998, 9999), (9, 9), (1, 3)]], ['0.0', '0.0', '0.1', '99.9', '100.0', '33.3'], 'nothing is rounded away')

# The repository's own table of the threads, kept by hand.
work = collections.Counter()
if said := refusal(lambda: work.update(credits.threads())):
    check(said, '', "the repository's own table")
print(f'{len(fails)} FAILURES' if fails else f"ALL CREDITS CHECKS PASSED; {credits.THREADS} has {sum(work.values()):,} tokens by {len(work)} models")
sys.exit(1 if fails else 0)
