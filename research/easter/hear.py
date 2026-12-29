#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Which old programs are about Easter, by what is said in them.

A program of Holy Week needn't say so in its title: Jack Benny's of Easter Sunday 1951 is "Sunset Boulevard", and a
detective's of Good Friday may never mention the day. So the recordings in research/easter/hear.json, those the
old-time radio stations have from Palm Sunday to Easter Monday of each year, the ones titled for Easter and what the
Easter survey found (find.py), are heard right through by a speech recognizer, and for each this prints how often it
names the day, the sentences that do with the one either side, and how it opens and closes, to pick from.

  hear.json   [[item, file, seconds, what it is, "station"], ...]; a sixth field, [from, to], has that much of it read
              whole, once an episode is picked, to say what it's about: by the shares from READS on, and they read no other

    python3 research/easter/hear.py 2 12     # the second of twelve shares (library-survey.yml's easterheard_ parts)
    python3 research/easter/hear.py 2 8 840  # the same of 840's own Easter, a week later on 1999's calendar (its easter840_
                                             # parts): KOTW's and WEMP's recordings, hear_840.json, saved as easter840_N

The words go to the run's log and nowhere else, as KOTW's and the commercials' do (research/kotw/listen.py). What is
saved, research/library/easterheard_N.json.gz, is counts alone: how often each of WORDS is said, and when the first is.
A recording heard before isn't heard again, so a second run hears what hear.json has gained since: the lineup's
stories and poems, 6925's shows and the Jukebox's songs, once picked.
Runs on GitHub's servers, which can reach the Archive and the recognizer's model. Needs ffmpeg and requirements/listen.txt.
"""
import glob
import gzip
import json
import os
import re
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LIBRARY = os.path.join(os.path.dirname(HERE), 'library')
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'kotw'))
import listen  # noqa: E402  (the recognizer, a recording's samples, and telephone numbers blotted)

WORDS = {'easter': r'\beaster\b(?! ?island)', 'friday': r'\bgood friday\b|\bpalm sunday\b|\bholy (?:week|thursday|saturday)\b', 'risen': r'\bresurrect\w*|\bis risen\b|\bhe is not here\b',
         'cross': r'\bcrucif\w*|\bcalvary\b|\bgolgotha\b|\bpilate\b', 'lent': r'\blent(?:en)?\b(?! (?:me|him|her|you|us|them|it|a|the))', 'bunny': r'\b(?:bunny|bunnies|rabbits?)\b',
         'eggs': r'\b(?:egg hunt|dye\w*|colou?r(?:ed|ing)? (?:the |some |those )?eggs?|jelly ?beans?|egg roll(?:ing)?)\b', 'bonnet': r'\bbonnets?\b|\bnew hats?\b', 'parade': r'\bparade\b', 'lily': r'\blil(?:y|ies)\b',
         'service': r'\bsunrise services?\b|\bpassover\b', 'april': r'\bapril fool\w*|\bspring\b'}
SAID = {k: re.compile(v, re.I) for k, v in WORDS.items()}
STRONG = ('easter', 'friday', 'risen', 'cross', 'lent', 'eggs', 'service')  # what a passage is printed for
MOST, OPENS, CLOSES, HOURS = 14, 45, 30, 4.6  # passages printed of one, the words of its opening and its end, and how long a share may run
READS = 17  # the first share that reads hear.json's picked stretches whole
WHOLE = ('numbers', 'jukebox', 'storytime')  # printed whole, a minute to a line: what a pirate said, what a comic song of 1917 sings, a story's every word


def share(rows, part, parts):
    """This share's recordings: the longest first, dealt out like cards, so the shares take about as long. Shares may be
    asked for by any run of numbers: a second round's 9 to 12, the first's 1 to 8 still being heard."""
    return sorted(rows, key=lambda r: (-(r[5][1] - r[5][0] if len(r) > 5 else r[2]), r[0], r[1]))[(part - 1) % parts::parts]


def before(kept):
    """What earlier runs heard, as each share saved it: {share: its rows}."""
    out = {}
    for p in glob.glob(os.path.join(LIBRARY, f'{kept}_*.json.gz')):
        with gzip.open(p, 'rt', encoding='utf-8') as f:
            out[int(re.search(r'_(\d+)\.', os.path.basename(p))[1])] = json.load(f)['heard']
    return out


def heard(said):
    """What was heard, [[seconds, text], ...], as counts of WORDS, when the first of STRONG is said, and the passages."""
    counts = {k: sum(len(rx.findall(t)) for _, t in said) for k, rx in SAID.items()}
    hits = [n for n, (_, t) in enumerate(said) if any(SAID[k].search(t) for k in STRONG)]
    out, last = [], -1
    for n in hits:
        a, b = max(last + 1, n - 1), min(len(said), n + 2)
        if a < b:
            out.append([said[max(a, 0)][0], ' '.join(t for _, t in said[a:b])])
            last = b - 1
    return {k: v for k, v in counts.items() if v}, round(said[hits[0]][0]) if hits else None, out


def main():
    part, parts = int(sys.argv[1]), int(sys.argv[2])
    listed, kept = (f'hear_{sys.argv[3]}.json', f'easter{sys.argv[3]}') if len(sys.argv) > 3 else ('hear.json', 'easterheard')
    old = before(kept)
    known = {(ident, name) for n, rows in old.items() for ident, name, secs, *_ in rows if secs and (n >= READS) == (part >= READS)}
    with open(os.path.join(HERE, listed), encoding='utf-8') as f:
        mine = share([r for r in json.load(f) if (r[0], r[1]) not in known and (len(r) > 5) == (part >= READS)], part, parts)
    ears, t0, done = listen.Listener(), time.time(), []
    print(f'share {part} of {parts}: {len(mine)} recordings, {sum(r[2] for r in mine) / 3600:.1f} hours', flush=True)
    for ident, name, _secs, what, station, *some in mine:
        if time.time() - t0 > HOURS * 3600:
            print(f'NOT HEARD, out of time: {ident}/{name}', flush=True)
            continue
        try:
            with tempfile.TemporaryDirectory() as folder:
                x = listen.decoded(ident, name, folder)
                a, b = some[0] if some else (0, len(x) / listen.SR)
                y = x[int(a * listen.SR):int(b * listen.SR)].astype('float32') / 32768
            told, _ = ears.model.transcribe(y, language='en', beam_size=1, condition_on_previous_text=False, vad_filter=True)
            said = [[a + s.start, listen.blot(s.text.strip())] for s in told]
        except Exception as e:  # noqa: BLE001  (a file gone or garbled: say so and go on)
            print(f'FAILED {ident}/{name}: {type(e).__name__}: {str(e)[:200]}', flush=True)
            done.append([ident, name, None, None, None])
            continue
        counts, first, passages = heard(said)
        words = ' '.join(t for _, t in said).split()
        done.append([ident, name, round(len(y) / listen.SR), counts, first])
        stamp = lambda t: f'{int(t // 60)}:{int(t % 60):02d}'  # noqa: E731
        print(f"\n## {station} | {what} | {ident}/{name} | {stamp(len(y) / listen.SR)} | {len(words)} words | " + (' '.join(f'{k}={v}' for k, v in counts.items()) or 'none'))
        print('OPENS ' + ' '.join(words[:OPENS]))
        whole = station in WHOLE or part >= READS
        if whole:
            minutes = {}
            for at, t in said:
                minutes.setdefault(int(at // 60), []).append(t)
            passages = [[60 * m, ' '.join(t)] for m, t in minutes.items()]
        for at, t in passages if whole else passages[:MOST]:
            print(f'[{stamp(at)}] {t}')
        if len(passages) > MOST and not whole:
            print(f'... and {len(passages) - MOST} more')
        print('CLOSES ' + ' '.join(words[-CLOSES:]), flush=True)
    again = {(r[0], r[1]) for r in done}
    with gzip.open(os.path.join(LIBRARY, f'{kept}_{part}.json.gz'), 'wt', encoding='utf-8') as f:
        json.dump({'heard': [r for r in old.get(part, []) if (r[0], r[1]) not in again] + done}, f, separators=(',', ':'), ensure_ascii=False)
    print(f'\n{len(done)} heard in {(time.time() - t0) / 60:.0f} minutes', flush=True)


if __name__ == '__main__':
    main()
