#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Who wrote what (the owner, 26 Dec 2026): how much of the project each Claude model has written, and how much people have,
going by who last wrote each line. For his records, and for anyone curious how the site was made.

  python3 tools/credits.py     counts what's committed, and writes credits/share.csv, each writer's share at the end of
                               every day the project changed, and credits/parts.csv, the same for each part of it as it
                               stands, with the work of the threads (credits/threads.csv, kept by hand) at its foot

The Who wrote what workflow (.github/workflows/credits.yml) runs it on main every night and commits both tables. It
counts the newest day, and any other that the table hasn't got as it ended, so a night without it loses nothing. It
needs every commit before the one checked out: in a clone that has only the newest, git fetch --unshallow first.
credits/README.md says what counts and what a count of lines can't show; tools/test_credits.py tests it.
"""
import collections
import csv
import datetime
import os
import pathlib
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo

ROOT = pathlib.Path(__file__).resolve().parent.parent
SHARE, PARTS, THREADS = 'credits/share.csv', 'credits/parts.csv', 'credits/threads.csv'
SWAPS = '.git-blame-ignore-revs'  # the commits that only swap one word for another everywhere, which GitHub's blame passes over too
CENTRAL = ZoneInfo('America/Chicago')  # the days are the owner's, wherever this runs
HUMAN = 'Human'

# The part of the project a file belongs to: the first of these that fits its path. A file in None doesn't count: this
# count itself, what a program wrote (catalogs, snapshots, locks, the research's data and the reports made of it, and
# the pictures tools/logo.py and tools/icons.js draw) and what others did (a license, a typeface). credits/README.md says it in words.
RULES = [(re.compile(path), part) for path, part in [
    (r'credits/', None),
    (r'(.*/)?README\.md$|research/(.*/)?(FINDINGS|heard|stations-to-come)\.md$', 'Notes'),
    (r'(audio|catalog|fonts|snapshots|src/logos|tools/fixtures|\.impeccable)/|icons/.*(?<!\.svg)$', None),
    (r'(LICENSE|package-lock\.json|requirements/.*\.txt)$', None),
    (r'(tools|research)/(.*/)?(test_[^/]*|gate_c\.js)$', 'Tests'),
    (r'research/.*\.(py|js|sh|yml)$', 'Research'),
    (r'research/', None),
    (r'news/', 'News'),
    (r'.*\.md$', 'Notes'),
    (r'src/(engine\b|stations\.json$)', 'Schedule'),
    (r'(src|icons)/', 'Page'),
    (r'tools/(voices|jingles)/.*\.(txt|json)$', 'Announcers'),
    (r'tools/', 'Tools'),
    (r'', 'Set-up'),
]]
ORDER = ['Schedule', 'Page', 'Announcers', 'News', 'Tools', 'Tests', 'Research', 'Notes', 'Set-up']

MODEL = re.compile(r'\bClaude ([A-Z][a-z]+ \d+(?:\.\d+)?)')  # "Claude Opus 5.6 <...>", in a commit's Co-Authored-By
LINE = re.compile(rb'^([0-9a-f]{40}) \d+ \d+', re.M)  # what git blame puts above each line: the commit that wrote it


def part_of(path):
    """The part of the project a file belongs to, or None if it doesn't count."""
    return next(part for rule, part in RULES if rule.match(path))


def git(*args):
    """What git answers, in bytes, whatever the person at the keyboard has set it up to add to its answers."""
    plain = ('color.ui=false', 'core.quotePath=false', 'log.showSignature=false', 'blame.ignoreRevsFile=')
    r = subprocess.run(['git', *(x for setting in plain for x in ('-c', setting)), *args], cwd=ROOT, capture_output=True)
    if r.returncode:
        sys.exit(f"git {args[0]} failed: {r.stderr.decode('utf-8', 'replace').strip()}")
    return r.stdout


class History:
    """The commit that's checked out and every one before it: who made each, and which of them last wrote a line."""

    def __init__(self):
        if git('rev-parse', '--is-shallow-repository').strip() != b'false':
            sys.exit("This clone has only the newest commits, and they don't say who wrote the rest: git fetch --unshallow first")
        log = git('log', '--reverse', '--format=%x1e%H%x1f%P%x1f%an%x1f%(trailers:key=Co-Authored-By,valueonly)', 'HEAD')
        self.commits = {}  # by hash, the oldest first: the commit it was built on, its author, and who else it credits
        for commit in log.decode('utf-8', 'replace').split('\x1e')[1:]:
            sha, parents, author, credit = commit.split('\x1f')
            self.commits[sha] = parents.split(' ')[0], author, credit
        swaps = ROOT / SWAPS
        swaps = set(re.findall(r'^[0-9a-f]{40}', swaps.read_text(encoding='utf-8'), re.M)) if swaps.exists() else set()
        self.passed = [x for sha, (_, author, _) in self.commits.items() if author.endswith('[bot]') or sha in swaps for x in ('--ignore-rev', sha)]
        log = git('log', '-m', '--no-renames', '--name-only', '--format=%x1e%H', 'HEAD')
        self.changed = collections.defaultdict(set)  # by file: the commits it's different after than before
        for commit in log.decode('utf-8', 'replace').split('\x1e')[1:]:
            sha, *files = commit.split('\n')
            for f in files:
                self.changed[f].add(sha)
        self.blamed = {}

    def writer(self, sha):
        """Whose the lines of a commit are: the model's that it names, or a person's. One of Claude's that names none, as
        a merge may not, goes with the last one before it on its branch that does. A bot's are nobody's (None)."""
        parent, author, credit = self.commits[sha]
        if author.endswith('[bot]'):
            return None
        if author != 'Claude' and 'Claude' not in credit:
            return HUMAN
        while not (named := MODEL.search(credit)) and parent:
            parent, _, credit = self.commits[parent]
        return named[1] if named else 'Claude'

    def count(self, commit):
        """Each part's lines as a commit on main left them: how many are each writer's. Who wrote a file's lines is the
        same on two days if no commit between them changed it, so git, which takes a while over each file, is asked
        about it once."""
        files = [f for f in git('ls-tree', '-r', '-z', '--name-only', commit).decode().split('\0') if f and part_of(f)]
        past = set(git('rev-list', commit).decode().split())
        state = {f: (f, len(self.changed[f] & past)) for f in files}
        ask = [f for f in files if state[f] not in self.blamed]
        with ThreadPoolExecutor(os.cpu_count()) as pool:
            self.blamed.update(zip((state[f] for f in ask), pool.map(lambda f: self.blame(commit, f), ask), strict=True))
        parts = collections.defaultdict(collections.Counter)
        for f in files:
            for sha, lines in self.blamed[state[f]].items():
                if who := self.writer(sha.decode()):
                    parts[part_of(f)][who] += lines
        return parts

    def blame(self, commit, path):
        """How many of a file's lines, as a commit left it, each commit wrote. A line that has only moved since, within
        its file or from another, or been set further in or out, is still by the one that wrote it, and so is one that a
        bot has changed (a version number, by dependabot) or a commit in SWAPS. A file that isn't text has none."""
        blame = git('blame', '-w', '-M', '-C', '--porcelain', *self.passed, commit, '--', path)
        return collections.Counter() if b'\0' in blame else collections.Counter(LINE.findall(blame))


def days():
    """The days on which something that counts changed, the newest first: {date: the last commit on main that did it}."""
    last = {}
    log = git('log', '--first-parent', '-m', '--no-renames', '--name-only', '--format=%x1e%H %ct', 'HEAD')
    for commit in log.decode('utf-8', 'replace').split('\x1e')[1:]:
        head, *files = commit.split('\n')
        sha, made = head.split(' ')
        if any(part_of(f) for f in files if f):
            last.setdefault(datetime.datetime.fromtimestamp(int(made), CENTRAL).strftime('%Y-%m-%d'), sha)
    return last


def percent(part, whole):
    """In percent, to a tenth, but never 0.0 while there is any of it, nor 100.0 while there is anything else."""
    if part in (0, whole):
        return '100.0' if part else '0.0'
    return f'{min(max(100 * part / whole, 0.1), 99.9):.1f}'


def shares(amounts, writers):
    """How much there is in all, and each writer's share of it."""
    return [sum(amounts.values()), *(percent(amounts[w], sum(amounts.values())) for w in writers)]


def counted_before():
    """credits/share.csv's rows, by date and commit. None, if the table isn't as this writes it, so that every day is
    counted afresh: two branches that both counted leave the lines of both in it once they're merged (.gitattributes)."""
    try:
        with open(ROOT / SHARE, encoding='utf-8', newline='') as f:
            header, *rows = csv.reader(f)
    except (OSError, ValueError):
        return {}
    if header[:3] != ['Date', 'Commit', 'Lines'] or any(len(r) != len(header) or not r[2].isdigit() for r in rows):
        return {}
    return {(r[0], r[1]): dict(zip(header, r, strict=True)) for r in rows}


def threads():
    """The tokens each model has written in the threads (credits/threads.csv), all told, in the order they come there."""
    work, seen = collections.Counter(), set()
    if not (ROOT / THREADS).exists():
        return work
    with open(ROOT / THREADS, encoding='utf-8', newline='') as f:
        rows = list(csv.reader(f))[1:]
    for row in rows:
        if len(row) != 5 or not all(row) or not row[3].isdigit() or not re.fullmatch(r'\d{4}-\d\d-\d\d', row[4]) or tuple(row[:2]) in seen:
            sys.exit(f'{THREADS}: a row is a thread, a model, what it did, its tokens in figures alone and a day (2026-12-26), '
                     f'and each model has one row a thread. This one is not so: {",".join(row)}')
        seen.add(tuple(row[:2]))
        work[row[1]] += int(row[3])
    return work


def write(path, rows):
    (ROOT / path).parent.mkdir(exist_ok=True)
    with open(ROOT / path, 'w', encoding='utf-8', newline='') as f:
        csv.writer(f, lineterminator='\n').writerows(rows)


def main():
    history, work, before = History(), threads(), counted_before()
    writers = [*dict.fromkeys([w for w in map(history.writer, history.commits) if w not in (None, HUMAN)] + [*work]), HUMAN]
    columns = [f'{w} %' for w in writers]
    share, parts, fresh = [['Date', 'Commit', 'Lines', *columns]], [['Part', 'Counted in', 'Total', *columns]], 0
    for date, sha in days().items():
        row = before.get((date, sha[:7]))
        if row and fresh:  # a writer with no column yet had written nothing by then
            share.append([date, sha[:7], row['Lines'], *(row.get(c, '0.0') for c in columns)])
            continue
        count = history.count(sha)
        everything = shares(sum(count.values(), collections.Counter()), writers)
        share.append([date, sha[:7], *everything])
        if not fresh:  # the newest: the parts as they stand
            parts += [['Everything', 'lines', *everything], *([p, 'lines', *shares(count[p], writers)] for p in ORDER if p in count)]
        fresh += 1
    if work:  # nobody has measured what people did, so that stays empty
        parts.append(['Work in the threads', 'tokens', *shares(work, writers)[:-1], ''])
    write(SHARE, share)
    write(PARTS, parts)

    wide = [max(len(str(r[i])) for r in parts) for i in range(len(parts[0]))]
    for r in parts:
        print('  '.join(str(x).ljust(w) if i < 2 else str(x).rjust(w) for i, (x, w) in enumerate(zip(r, wide, strict=True))).rstrip())
    print(f'\n{PARTS} has this table, and {SHARE} the shares on each of {len(share) - 1} days, {fresh} of them counted this time.')
    status = git('status', '--porcelain', '-z', '--no-renames', '--untracked-files=all').decode('utf-8', 'replace').split('\0')
    if loose := [s[3:] for s in status if s and part_of(s[3:])]:
        print(f"Not in it, because it isn't committed: {', '.join(loose[:5])}{f' and {len(loose) - 5} more' if len(loose) > 5 else ''}.")


if __name__ == '__main__':
    main()
