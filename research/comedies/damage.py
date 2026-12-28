#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Where a damaged old radio recording is broken, and whether its other copies are.

The loudness measuring (tools/loudness_survey.js) reads every recording on the air whole, and where the highest peak is 6
decibels or more past full scale the file has, as a rule, a broken spot: a part of it that decodes to a burst of noise, far
louder than the program. But the highest peak is all it says. A very loud recording's own words go as far past full scale
with nothing wrong with it, and one burst of a twentieth of a second isn't many. So this reads every copy of each of those
(research/library/damaged.json; Matt's yes to looking for clean ones, 28 Dec 2026) from one end to the other, and says

  bursts    where it's past full scale by 2 decibels or more, and 15 or more above its own talk, for how long and how far
  broken    how many times the decoder said that a part of the file made no sense: a sound file has none
  sound     how it sounds otherwise, at hear.py's three places, by hear.py's measures

A real voice encoded here and then broken in eight places (a few bytes wrong, a piece missing, 512 bytes of zeros) had 4 to
18 such complaints and up to three bursts, 3 to 17 decibels past full scale; before, neither (28 Dec 2026).

Of a series that hear.py hasn't been through ("hear"), it then hears the one on the air and the best of the others, their
openings and middles, to show whether they're the same broadcast: how much of what's said they share, and in the run's log,
and nowhere else, the words.

    python3 research/comedies/damage.py 1 3     the first of three shares (library-survey.yml's damage_ parts)
    python3 research/comedies/damage.py --file RECORDING...   what's wrong with these files, on this machine

Writes research/library/damage_N.json.gz: each recording's copies, the one on the air first, with what was found of each. A
later run reads only the copies that no run has, and adds them. hear.py goes by all of it (faults()). Runs on GitHub's
servers, which can reach the Archive's files. Needs ffmpeg, numpy and requirements/listen.txt.
"""
import glob
import gzip
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'kotw'))
import alike  # noqa: E402
import hear  # noqa: E402

LIST = os.path.join(hear.LIBRARY, 'damaged.json')
BLOCK = 20  # to a second
PAST, ABOVE = 2, 15  # decibels: past full scale, and above the talk
APART = 0.5  # seconds between two bursts
KEPT = 40  # the most bursts written down of one copy
OTHERS = 2  # of the other copies, how many are heard


def shape(path):
    """A file's samples a second and channels."""
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=sample_rate,channels', '-of', 'json', path], capture_output=True, check=True)
    s = json.loads(r.stdout)['streams'][0]
    return int(s['sample_rate']), min(2, int(s['channels']))


def whole(path, folder=None):
    """What reading a file from end to end finds; and, with a folder, its samples at hear.py's rate and at the recognizer's,
    left there for the rest."""
    import numpy as np
    rate, sides = shape(path)
    size = rate // BLOCK * sides
    more = [] if not folder else ['-map', '[b]', '-ac', '1', '-ar', str(hear.RATE), '-f', 's16le', os.path.join(folder, 'sound'), '-map', '[c]', '-ac', '1', '-ar', '16000', '-f', 's16le', os.path.join(folder, 'words')]
    graph = '[0:a:0]highpass=f=20:poles=2' + (',asplit=3[a][b][c]' if folder else '[a]')
    peaks, powers, samples = [], [], 0
    with tempfile.TemporaryFile() as said:
        ff = subprocess.Popen(['ffmpeg', '-nostdin', '-hide_banner', '-nostats', '-v', 'warning', '-y', '-i', path, '-filter_complex', graph,
                               '-map', '[a]', '-ac', str(sides), '-ar', str(rate), '-f', 'f32le', 'pipe:1', *more], stdout=subprocess.PIPE, stderr=said)
        while data := ff.stdout.read(4 * size * 400):
            x = np.frombuffer(data[:len(data) // 4 * 4], np.float32)
            samples += len(x)
            x = x[:len(x) // size * size].reshape(-1, size)
            peaks.append(np.abs(x).max(axis=1))
            powers.append((x ** 2).mean(axis=1))
        ff.wait()
        said.seek(0)
        lines = said.read().decode('utf-8', 'replace').splitlines()
    if not samples:
        raise OSError(' '.join(lines)[-160:] or 'no sound')
    peak, level = 20 * np.log10(np.concatenate(peaks) + 1e-9), 10 * np.log10(np.concatenate(powers) + 1e-12)
    talk = float(np.median(level[level > -50])) if (level > -50).any() else -50
    bursts = []
    for k in np.nonzero((peak >= PAST) & (peak >= talk + ABOVE))[0]:
        at = float(k) / BLOCK
        if bursts and at - bursts[-1][1] < APART:
            bursts[-1][1:] = [at + 1 / BLOCK, max(bursts[-1][2], float(peak[k])), bursts[-1][3] + 1]
        else:
            bursts.append([at, at + 1 / BLOCK, float(peak[k]), 1])
    return {'secs': round(samples / sides / rate, 1), 'talk': round(talk, 1), 'peak': round(float(peak.max()), 1), 'bursts': len(bursts), 'noise': round(sum(b[3] for b in bursts) / BLOCK, 2),
            'at': [[round(a, 1), round(top, 1)] for a, _, top, _ in bursts[:KEPT]],
            'broken': sum(bool(re.search(r'Header missing|Invalid data|backstep|overread|big_values|invalid block|invalid new|error while decoding|Error (?:while|submitting)', x, re.I)) for x in lines),
            'format': any('Changing audio frame' in x or 'on the fly' in x for x in lines)}


def places(folder):
    """A copy's sound at hear.py's three places, by hear.py's measures, and its opening and middle for the recognizer."""
    import numpy as np
    x, w = (np.memmap(os.path.join(folder, n), np.int16, 'r') for n in ('sound', 'words'))

    def part(y, rate, start, secs):
        return np.array(y[int(start * rate):int((start + secs) * rate)], np.float32) / 32768
    secs = len(w) / 16000
    sound = hear.quality(np.concatenate([part(x, hear.RATE, secs * at, hear.STRETCH) for at in hear.PLACES]))
    return sound, [part(w, 16000, 0, hear.OPENING), part(w, 16000, secs / 2, hear.MIDDLE)]


def read(copy, words):
    """What reading one copy finds, and, if its words are wanted, its opening and middle; or why it couldn't be read."""
    import listen
    ident, name = copy[:2]
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, 'recording')
        try:
            subprocess.run(['curl', '-sSfL', '--retry', '4', '--retry-all-errors', '--max-time', '900', '-A', listen.UA, '-o', path, listen.archive.download_url(ident, name)], check=True, capture_output=True)
            found = whole(path, folder)
            found['q'], heard = places(folder)
            return found, heard if words else None
        except Exception as e:  # noqa: BLE001  (a file gone or garbled: say so and go on)
            why = getattr(e, 'stderr', b'') or str(e).encode()
            return {'failed': f"{type(e).__name__}: {why.decode('utf-8', 'replace').strip()[-160:]}"}, None


def sound(found):
    """Whether a copy came through from end to end with nothing broken."""
    return 'failed' not in found and not found['bursts'] and not found['broken'] and not found['format']


def rank(copy, found):
    """Which of a recording's copies is best: those with nothing broken first, then by how they sound."""
    return ('failed' not in found, sound(found), -min(20, found.get('bursts', 0)), hear.score({'k': copy[3]}, found['q']) if found.get('q') else -99)


def same(a, b):
    """How much of what's said in one stretch another has too, by every four words in a row, from 0 to 1."""
    x, y = set(alike.sketch(a)), {n for n in alike.sketch(b)}
    return round(len(x & y) / min(len(x), len(y)), 2) if x and y else 0


def line(copy, found, mark=' '):
    if 'failed' in found:
        return f'{mark} {copy[0]}/{copy[1]}: {found["failed"]}'
    q = found['q']
    return (f"{mark} {copy[3]:3d} kb/s {found['secs'] / 60:5.1f} min, talk {found['talk']}, peak {found['peak']:+}, {found['bursts']} bursts ({found['noise']} s), {found['broken']} broken{', its format changes' if found['format'] else ''}, "
            + (f"score {hear.score({'k': copy[3]}, q):.1f} (clean {q['voice'] - q['floor']:.1f}, top {q['top']}, clip {q['clip']})" if q else 'not measured')
            + f" | {copy[0]}/{copy[1]}" + (' | at ' + ' '.join(f'{int(a // 60)}:{a % 60:04.1f}{top:+.0f}' for a, top in found['at'][:12]) if found['at'] else ''))


def main():
    import pace  # FOR ONE RUN
    pace.main()
    return
    if '--file' in sys.argv:
        for path in sys.argv[sys.argv.index('--file') + 1:]:
            print(os.path.basename(path), json.dumps(whole(path)))
        return
    part, parts = map(int, sys.argv[1:3])
    out, own, known = os.path.join(hear.LIBRARY, f'damage_{part}.json.gz'), [], set()
    for p in glob.glob(os.path.join(hear.LIBRARY, 'damage_*.json.gz')):
        with gzip.open(p, 'rt', encoding='utf-8') as f:
            rows = json.load(f)['shows']
        known |= {tuple(c[:2]) for x in rows for c in x['c'] if 'failed' not in c[4]}
        own = rows if p == out else own
    with open(LIST, encoding='utf-8') as f:
        left = [{**x, 'air': x['c'][0][:2], 'c': [c for n, c in enumerate(x['c']) if tuple(c[:2]) not in known or (not n and x.get('hear'))]} for x in json.load(f)['shows'] if any(tuple(c[:2]) not in known for c in x['c'])]
    shows = left[part - 1::parts]
    import listen
    ears, t0, done = listen.Listener(), time.time(), []
    with ThreadPoolExecutor(5) as pool:
        waiting = [(x, [pool.submit(read, c, x.get('hear')) for c in x['c']]) for x in shows]
        for x, its in waiting:
            got = [i.result() for i in its]
            print(f"\n## {x['s']} | {x['n']} | {x['d']} | {x['t']}", flush=True)
            order = sorted(range(1, len(got)), key=lambda k: rank(x['c'][k], got[k][0]), reverse=True)
            for k in [0, *order]:
                print(line(x['c'][k], got[k][0], '*' if x['c'][k][:2] == x['air'] else ' '), flush=True)
            row = {**{k: x[k] for k in 'sndt'}, 'c': [[*c, found] for c, (found, _) in zip(x['c'], got, strict=True)]}
            if x.get('hear'):
                said = {}
                for k in [0, *order[:OTHERS]]:
                    if got[k][1]:
                        said[k] = [listen.blot(ears.hear(y)[0]) for y in got[k][1]]
                        print(f"{'ON THE AIR' if k == 0 else 'COPY'} {x['c'][k][0]}/{x['c'][k][1]}\nOPENS {' '.join(said[k][0].split()[:150])}\nMIDDLE {' '.join(said[k][1].split()[:100])}", flush=True)
                row['same'] = {k: [same(a, b) for a, b in zip(said[0], said[k], strict=True)] for k in said if k and 0 in said}
                print('SHARED', row['same'], flush=True)
            done.append(row)
            its.clear()
            got.clear()
    with gzip.open(out, 'wt', encoding='utf-8') as f:
        json.dump({'shows': own + done}, f, separators=(',', ':'), ensure_ascii=False)
    print(f'\n{len(done)} recordings, {sum(len(r["c"]) for r in done)} copies, in {(time.time() - t0) / 60:.0f} minutes', flush=True)


if __name__ == '__main__':
    main()
