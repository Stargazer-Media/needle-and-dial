#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""What has failed on listeners' devices in the last three days (docs/faults.md): python3 tools/faults.py [FILE]

When the radio fails, its page tells a program of the site's own at Cloudflare what failed, which counts it (src/faults.js,
listeners/faults.js). This reads the counts from there (faults, in src/site.json), or from a FILE of them, and writes them up
in dist/faults.md. .github/workflows/faults.yml runs it every few hours and keeps an issue open while there's something to mend.

Anybody can send that program a report that isn't the radio's, and what's written here is public. So nothing goes in it but
what the site itself has in its own files: a function the page's script has, a recording its catalogs name, a sort of error
from the list here. Reports of anything else are only counted.

Under GitHub Actions it sets the step outputs status (ok, or faults) and title. It exits 0 whatever it finds, and 1 if the
program doesn't answer.
"""
import argparse
import collections
import datetime
import json
import os
import pathlib
import re
import sys
import time
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from ndlib import ROOT, SITE, TABLE  # noqa: E402

DAYS, MOST = 3, 20  # how far back, and how many of a kind are listed
# Each kind of failure: what it's called, how many reports make it one to mend (None: it's only counted, being nothing that the
# site can mend), and how the title has it, for one and for more.
KINDS = {
    'start': ("The page's script failed before the radio was up", 1, 'error that stops the radio from starting', 'errors that stop the radio from starting'),
    'code': ("The page's script failed with the radio up", 1, "error in the page's script", "errors in the page's script"),
    'file': ("A file of the site's own wasn't there", 1, "missing file of the site's own", "missing files of the site's own"),
    'sound': ("The browser wouldn't make or play a sound of the site's own", 3, "sound that won't play", "sounds that won't play"),
    'late': ('There was no radio a minute after the page opened', 3, "page that stays without its radio", 'sorts of page that stay without their radio'),
    'recording': ("A recording wouldn't load, in three tries", 3, "recording that won't load", "recordings that won't load"),
    'slow': ('A recording kept its listener waiting, 18 seconds or more', None),
    'locked': ("The radio stopped with the screen locked, and couldn't start again by itself", None),
    'archive': ('The Internet Archive was out of reach', None),
}
ERRORS = set("""Error TypeError ReferenceError RangeError SyntaxError URIError EvalError AggregateError InternalError AbortError
    DataCloneError EncodingError InvalidAccessError InvalidCharacterError InvalidStateError NetworkError NotAllowedError NotFoundError
    NotReadableError NotSupportedError OperationError QuotaExceededError SecurityError TimeoutError UnknownError""".split())
SOUNDS = {'silence': 'silence, which the radio starts with', 'loading': "silence, while a recording's on its way", 'interval': 'an interval signal', 'id': 'a station ID',
          'imaging': 'a sweeper or a jingle', 'news': 'a newscast', 'standby': '"Please stand by"', 'bytes': "a recording of 840's, cut to length"}
WHY = {'1': 'given up', '2': 'the connection failed', '3': "couldn't be decoded", '4': "not there, or not in a form the browser plays"}  # a browser's numbers for it (MediaError)


def counts(tries=3, wait=20):
    """The program's own counts: [{day, build, kind, what, browser, system, n}, ...], day in days since 1970 began."""
    for n in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(SITE['faults'], headers={'User-Agent': 'needle-and-dial'}), timeout=30) as r:
                return json.load(r)['faults']
        except (OSError, ValueError, KeyError) as e:
            err = e
        if n + 1 < tries:
            time.sleep(wait)
    sys.exit(f"the error reports' program doesn't answer: {err}")


class Known:
    """What the site has in its own files: the words of the page's scripts, and the recordings its catalogs and snapshots name."""

    def __init__(self):
        self.words = set(re.findall(r'[\w$]+', ''.join(p.read_text(encoding='utf-8') for d in ('engine', 'page') for p in sorted((ROOT / 'src' / d).glob('*.js')))))
        self.texts = None

    def recording(self, name):
        if self.texts is None:
            self.texts = [p.read_text(encoding='utf-8') for d in ('catalog', 'snapshots') for p in sorted((ROOT / d).glob('*.json'))]
        ways = {json.dumps(name)[1:-1], json.dumps(name, ensure_ascii=False)[1:-1]}
        return any(w in t for w in ways for t in self.texts)


def told(kind, what, known):
    """A report's words as they're listed, and what of them tells one failure from another; None if they aren't the radio's."""
    if kind in ('start', 'code'):
        m = re.fullmatch(r'(\w+) at (\d+:\d+)(?: in ([\w$]+))?', what)
        if not m or m[1] not in ERRORS or (m[3] and m[3] not in known.words):
            return None
        return (f'{m[1]} in `{m[3]}`' if m[3] else f'{m[1]} at line {m[2]}'), m[2]
    if kind == 'late':
        return ('Waiting for its schedule' if what else 'Nothing says why'), ''
    if kind == 'file':
        return {'week': ("A week's schedule", ''), 'station': ("A station's records", ''), 'jukebox': ("The Jukebox's records", '')}.get(what)
    if kind == 'sound':
        a, _, b = what.partition(' ')
        if a == 'start' and b in ERRORS:
            return f"All sound: the browser couldn't start it ({b})", ''
        if a in SOUNDS and (b in WHY or (a == 'bytes' and b in ('silent', 'refused'))):
            return f'{SOUNDS[a][0].upper()}{SOUNDS[a][1:]}: {WHY.get(b) or ("no sound in it" if b == "silent" else "refused")}', ''
        return None
    if kind == 'recording':
        m = re.fullmatch(r'([a-z0-9]+) ([1-4]) ([\w.-]+)/(.+)', what)
        names = {s['key']: s['name'] for s in TABLE['stations']}
        if not m or m[1] not in names or not known.recording(m[3]) or not known.recording(m[4]):
            return None
        return f'{names[m[1]]}: `{m[4]}`, of [{m[3]}](https://archive.org/details/{m[3]}): {WHY[m[2]]}', ''
    return ('', '') if kind in KINDS else None


def date(day):
    d = datetime.date(1970, 1, 1) + datetime.timedelta(days=day)
    return f'{d:%B} {d.day}'


def sort(rows, today, known):
    """The last DAYS days' reports by kind: {kind: {what: {n, on: Counter of browsers, days: Counter, at: Counter of (line, build)}}}, and
    how many said what the radio doesn't."""
    found, odd = {k: {} for k in KINDS}, 0
    for r in rows:
        if r['day'] <= today - DAYS:
            continue
        t = told(r['kind'], r['what'], known) if r['kind'] in KINDS else None
        if not t:
            odd += r['n']
            continue
        one = found[r['kind']].setdefault(t[0], {'n': 0, 'on': collections.Counter(), 'days': collections.Counter(), 'at': collections.Counter()})
        one['n'] += r['n']
        one['on'][f"{r['browser']} on {r['system']}"] += r['n']
        one['days'][r['day']] += r['n']
        if t[1]:
            one['at'][f"line {t[1]} of build `{r['build']}`"] += r['n']
    return found, odd


def to_mend(found):
    """{kind: how many things of it there are to mend}, where there are any."""
    least = lambda kind, what: 1 if kind == 'sound' and what.startswith('All sound') else KINDS[kind][1]  # noqa: E731
    n = {k: sum(1 for what, x in some.items() if KINDS[k][1] and x['n'] >= least(k, what)) for k, some in found.items()}
    return {k: v for k, v in n.items() if v}


def headline(found):
    """The issue's title. It changes only as something new fails or something's mended, since each change sends an email."""
    some = [f'{n} {KINDS[k][2 if n == 1 else 3]}' for k, n in to_mend(found).items()]
    if not some:
        return f"Nothing to mend has been reported by listeners' radios in {DAYS} days"
    return "Listeners' radios: " + (', '.join(some[:-1]) + (',' if some[2:] else '') + ' and ' if some[1:] else '') + some[-1]


def report(found, odd, today):
    out = [f'## {headline(found)}', '', f"What the radio's own error reports say, from {date(today - DAYS + 1)} to {date(today)} by the clock in Greenwich. They don't say who sent them, and "
           "somebody who meets the same failure on another visit counts again. [docs/faults.md](https://github.com/Stargazer-Media/needle-and-dial/blob/main/docs/faults.md) says how to find a line in the page's script.", '']
    for k, some in found.items():
        total = sum(x['n'] for x in some.values())
        if not total:
            continue
        out.append(f'**{KINDS[k][0]}: {total:,}**')
        ranked = sorted(some.items(), key=lambda x: (-x[1]['n'], x[0]))
        for what, x in ranked[:MOST]:
            on = ', '.join(f'{b} ({n:,})' if len(x['on']) > 1 else b for b, n in x['on'].most_common(6)) + (' and others' if len(x['on']) > 6 else '')
            days = ', '.join(f'{date(d)} ({n:,})' if len(x['days']) > 1 else date(d) for d, n in sorted(x['days'].items()))
            at = ', '.join(a for a, _ in x['at'].most_common(3))
            out.append('- ' + (f"{what}: {x['n']:,}. " if what else '') + f"{on[0].upper()}{on[1:]}; {days}." + (f' It was {at}.' if at else ''))
        if ranked[MOST:]:
            out.append(f'- And {len(ranked) - MOST:,} more.')
        out.append('')
    if not any(found.values()):
        out += ['Nothing at all was reported.', '']
    if odd:
        out += [f"{odd:,} more said what the radio doesn't say, so they came from somewhere else, and aren't listed.", '']
    return '\n'.join(out)


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('file', nargs='?', help="the counts, as the program gives them, instead of asking it")
    a = ap.parse_args(argv)
    rows = json.loads(pathlib.Path(a.file).read_text(encoding='utf-8'))['faults'] if a.file else counts()
    today = int(time.time() // 86400)
    found, odd = sort(rows, today, Known())
    text, title = report(found, odd, today), headline(found)
    (ROOT / 'dist').mkdir(exist_ok=True)
    (ROOT / 'dist' / 'faults.md').write_text(text, encoding='utf-8')
    print(text)
    for name, more in (('GITHUB_OUTPUT', f'status={"faults" if to_mend(found) else "ok"}\ntitle={title}\n'), ('GITHUB_STEP_SUMMARY', text)):
        if os.environ.get(name):
            with open(os.environ[name], 'a', encoding='utf-8') as f:
                f.write(more)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
