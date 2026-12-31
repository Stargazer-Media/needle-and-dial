#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Which of the ships' tapes are in Dutch, by what a speech recognizer makes of the voices on them.

Radio Caroline, Radio Northsea and Radio Atlantis broadcast in Dutch for part of the day, some of it with DJs whose names
are English (Ron Dolman and Dennis King, 7 January 1973), so a tape's name doesn't always tell (ships.py). 558 airs both,
and a title says when its tape is in Dutch; the Dutch ones move to a station of their own one day (the owner, 27 Dec 2026). A
tape this finds to be in Dutch is marked in fixes.json ("dutch").

Of each of their tapes from 1970 to 1980 this takes stretches of WINDOW seconds spread evenly over it, finds the voices in
them, and asks the recognizer which language each of the longest is in. The records are mostly sung in English on either
service, so what tells a Dutch tape is how many of its voices are Dutch, not whether most are.

    python3 research/pirates/tongue.py 2 6     # the second of six shares (library-survey.yml's pirates_tongue_ parts)
    python3 research/pirates/tongue.py         # what the shares found goes into tongue.json

A share saves, in research/library/pirates_tongue_N.json.gz: by 'item/file', each voice asked about, as [the second it starts
at, how long it is, its language, how sure of it in hundredths]. No words are written down. tongue.json has every tape heard
so far, with how many of its voices are in Dutch and how many it was asked about, and a tape in it isn't heard again. A tape
takes about a minute and a half, so a share stops before its job's five hours are up and the next run goes on from there. On
28 Dec 2026 it had heard 885, with 960 to go. A program in Dutch has a third or more of its voices in Dutch (the rest are the
records), one in English hardly any. Runs on GitHub's servers, which can reach the Archive and the recognizer's model. Needs
ffmpeg and requirements/listen.txt.
"""
import concurrent.futures
import glob
import gzip
import hashlib
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'kotw'))
import listen  # noqa: E402  (the recognizer, and a stretch of a recording)
import ships  # noqa: E402

library = listen.library
# Whisper base, which knows 99 languages (MIT licence), as faster-whisper reads it, at one commit of its repository
MODEL, REVISION = 'Systran/faster-whisper-base', 'ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66'
SPOKE_DUTCH = {'caroline', 'northsea', 'atlantis'}  # the stations with a service in it, between these years
FIRST, LAST = 1970, 1980
WINDOW, APART, FEWEST, MOST = 40, 450, 8, 16  # seconds of a stretch, seconds of tape for each, and how many a tape gets
SHORTEST, VOICES = 3, 2  # seconds a voice must last to be asked about, and how many of a stretch's are
AT_ONCE = 3  # stretches asked of the Archive at a time
LONGEST = 4.5 * 3600  # seconds a share goes on for: a job has five hours, and what it found is saved at its end
HEARD = os.path.join(HERE, 'tongue.json')


def doubtful(k, of):
    """Share k of the tapes whose language their names may not say: each is in the same share however the list changes, as
    fixes.json may while the shares wait their turn. Those in tongue.json have been heard."""
    with open(HEARD, encoding='utf-8') as f:
        heard = json.load(f)
    here = [t for t in ships.tapes() if t['st'] in SPOKE_DUTCH and (not t['when'] or FIRST <= int(t['when'][:4]) <= LAST) and f"{t['i']}/{t['f']}" not in heard]
    return [t for t in here if int(hashlib.sha1(f"{t['i']}/{t['f']}".encode()).hexdigest(), 16) % of == k - 1]


def windows(secs):
    """Where in a tape to listen: the start of each stretch, evenly spread, none in its first or last half minute."""
    n = min(MOST, max(FEWEST, round(secs / APART)))
    return [round(30 + (secs - 60 - WINDOW) * k / (n - 1)) for k in range(n)]


def voices(x):
    """The longest voices of a stretch, spoken or sung: (first sample, last), in the order they come."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps
    found = [(s['start'], min(s['end'], s['start'] + 30 * listen.SR)) for s in get_speech_timestamps(x, VadOptions(min_silence_duration_ms=700))]
    long = sorted((s for s in found if s[1] - s[0] >= SHORTEST * listen.SR), key=lambda s: s[0] - s[1])[:VOICES]
    return sorted(long)


def main(k, of):
    from faster_whisper import WhisperModel
    todo = doubtful(k, of)
    model, got, t0 = WhisperModel(MODEL, revision=REVISION, device='cpu', compute_type='int8', cpu_threads=os.cpu_count() or 4), {}, time.time()
    with concurrent.futures.ThreadPoolExecutor(AT_ONCE) as pool:
        for n, t in enumerate(todo, 1):
            if time.time() - t0 > LONGEST:
                print(f'{len(todo) - n + 1} left for the next run', flush=True)
                break
            key, starts, heard, failed = f"{t['i']}/{t['f']}", windows(t['d']), [], 0
            for at, took in [(at, pool.submit(listen.audio, t['i'], t['f'], at, WINDOW)) for at in starts]:
                try:
                    x = took.result()
                except Exception as e:  # noqa: BLE001  (a stretch that won't come: the others will do)
                    failed += 1
                    print(f'  [{key} at {at}: {type(e).__name__}]', flush=True)
                    continue
                for a, b in voices(x):
                    lang, sure, _ = model.detect_language(x[a:b])
                    heard.append([round(at + a / listen.SR), round((b - a) / listen.SR), lang, round(100 * sure)])
            got[key] = heard
            dutch = [v for v in heard if v[2] == 'nl']
            print(f"{n}/{len(todo)} {time.time() - t0:.0f} s | {len(dutch)} of {len(heard)} voices in Dutch{f', {failed} stretches failed' if failed else ''} | {t['st']} {t['when']} | {key}", flush=True)
    library.write(f'pirates_tongue_{k}', {'tapes': got}, [f'# The ships’ tapes by language, share {k} of {of}', '', f'{len(got):,} tapes; {sum(any(v[2] == "nl" for v in h) for h in got.values()):,} with a voice in Dutch.'])


def gather():
    """tongue.json, with what the shares found."""
    with open(HEARD, encoding='utf-8') as f:
        heard = json.load(f)
    for path in glob.glob(os.path.join(os.path.dirname(HERE), 'library', 'pirates_tongue_*.json.gz')):
        with gzip.open(path, 'rt', encoding='utf-8') as f:
            heard |= {key: [sum(v[2] == 'nl' for v in said), len(said)] for key, said in json.load(f)['tapes'].items()}
    with open(HEARD, 'w', encoding='utf-8') as f:
        f.write('{\n' + ',\n'.join(f' {json.dumps(key, ensure_ascii=False)}: {json.dumps(heard[key])}' for key in sorted(heard)) + '\n}\n')
    print(len(heard), 'tapes heard')


if __name__ == '__main__':
    if len(sys.argv) == 1:
        sys.exit(gather())
    if len(sys.argv) != 3 or not all(a.isdigit() for a in sys.argv[1:]) or not 1 <= int(sys.argv[1]) <= int(sys.argv[2]):
        sys.exit('which share, and of how many? tongue.py 2 6')
    main(int(sys.argv[1]), int(sys.argv[2]))
