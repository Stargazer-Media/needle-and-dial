#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""For one run, 28 Dec 2026, and not kept: how fast each copy of a broadcast runs beside the first, and how far the notes
held in its music are from a piano tuned to A 440, to tell which copy runs at the right speed.

    python3 research/comedies/pace.py 1 2     # the first of two shares of pace.json
    python3 research/comedies/pace.py --files one.mp3 another.mp3
"""
import json
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 8000


def samples(path):
    r = subprocess.run(['ffmpeg', '-nostdin', '-v', 'error', '-i', path, '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'], capture_output=True)
    return np.frombuffer(r.stdout[:len(r.stdout) // 2 * 2], np.int16).astype(np.float32) / 32768


def held(x):
    """The notes held in a recording: (when, in seconds, their pitch in Hz), one for each quarter second of each."""
    n, hop, w = 8192, 2048, np.hanning(8192).astype(np.float32)
    lo, hi = int(200 * n / SR), int(1700 * n / SR)
    frames = []
    for i in range(0, len(x) - n, hop):
        m = np.abs(np.fft.rfft(x[i:i + n] * w))[lo - 2:hi + 2]
        base = np.median(m[:len(m) // 40 * 40].reshape(40, -1), axis=1).repeat(len(m) // 40)
        base = np.pad(base, (0, len(m) - len(base)), mode='edge') + 1e-6
        k = np.nonzero((m[1:-1] > m[:-2]) & (m[1:-1] >= m[2:]) & (m[1:-1] > 9 * base[1:-1]) & (m[1:-1] > .15))[0] + 1
        a, b, c = np.log(m[k - 1] + 1e-9), np.log(m[k] + 1e-9), np.log(m[k + 1] + 1e-9)
        frames.append((k + .5 * (a - c) / (a - 2 * b + c + 1e-12) + lo - 2) * SR / n)
    out = []
    for i in range(2, len(frames) - 2):
        for f in frames[i]:
            if all(len(g) and np.abs(1200 * np.log2(g / f)).min() < 9 for g in (frames[i - 2], frames[i - 1], frames[i + 1], frames[i + 2])):
                out.append((i * hop / SR + n / 2 / SR, f))
    if not out:
        return np.zeros((0, 2))
    out = np.array(out)
    bins, count = np.unique(np.round(out[:, 1] * 2), return_counts=True)  # a hum is no note: it's there from end to end
    hum = {b for b, c in zip(bins, count) if c > .06 * len(frames)}
    return out[[round(f * 2) not in hum for f in out[:, 1]]]


def tuning(notes):
    """How many cents they're off, how surely (0 to 1), and how many there are."""
    if len(notes) < 20:
        return None, 0, len(notes)
    z = np.exp(2j * np.pi * 12 * np.log2(notes[:, 1] / 440)).mean()
    return round(float(np.angle(z) / 2 / np.pi * 100), 1), round(float(abs(z)), 2), len(notes)


def envelope(x):
    y = np.diff(x, prepend=0)
    e = np.log10((y[:len(y) // 80 * 80].reshape(-1, 80) ** 2).mean(axis=1) + 1e-7)
    c = np.cumsum(np.pad(e, (101, 100), mode='edge'))
    return (e - (c[201:] - c[:-201]) / 201).astype(np.float32)


def match(seg, F, B2, m, size):
    """The best place in b for a stretch of a, and how alike the two are there."""
    t = seg - seg.mean()
    n = len(t)
    t = t / (np.linalg.norm(t) + 1e-9)
    c = np.fft.irfft(F * np.conj(np.fft.rfft(t, size)), size)[:m - n]
    r = c / np.sqrt(np.maximum(B2[n:m] - B2[:m - n], 1e-6))
    k = int(np.argmax(r))
    return float(r[k]), k


def beside(a, b, secs=25, places=14):
    """Where each of some stretches of a is in b: (when in a, when in b, how much longer it is there, how alike)."""
    size = 1 << int(np.ceil(np.log2(len(b) + 4000)))
    F, B2, out = np.fft.rfft(b, size), np.concatenate([[0], np.cumsum(b.astype(np.float64) ** 2)]), []
    for at in np.linspace(.03, .97 - secs * 100 / len(a), places):
        i = int(at * len(a))
        seg = a[i:i + secs * 100]

        def tried(s):
            n = int(len(seg) * s)
            return (*match(np.interp(np.linspace(0, len(seg) - 1, n), np.arange(len(seg)), seg), F, B2, len(b), size), s)
        best = max(tried(s) for s in np.arange(.88, 1.125, .01))
        best = max(tried(s) for s in np.arange(best[2] - .01, best[2] + .0101, .002))
        out.append((round(i / 100, 1), round(best[1] / 100, 1), round(float(best[2]), 3), round(best[0], 2)))
    return out


def told(x):
    notes = held(x)
    end = len(x) / SR
    last = notes[notes[:, 0] > end - 60] if len(notes) else notes
    tail, at = [], None
    for t, f in last:
        if not tail or abs(1200 * np.log2(f / tail[-1][1])) > 25 or t - at > .6:
            tail.append([round(float(end - t), 1), round(float(f), 1), 1])
        else:
            tail[-1][2] += 1
        at = t
    thirds = [tuning(notes[(notes[:, 0] >= end * k / 3) & (notes[:, 0] < end * (k + 1) / 3)])[:2] for k in range(3)] if len(notes) else []
    return tuning(notes), thirds, [t for t in tail if t[2] >= 3][-9:]


def fetch(copy, folder):
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'kotw'))
    import listen
    path = os.path.join(folder, 'recording')
    subprocess.run(['curl', '-sSfL', '--retry', '4', '--retry-all-errors', '--max-time', '900', '-A', listen.UA, '-o', path, listen.archive.download_url(*copy[:2])], check=True, capture_output=True)
    return samples(path)


def show(job):
    name, cs, xs, out = job[0], job[1], [], [f'\n## {job[0]}']
    for c in cs:
        try:
            if os.path.exists(c[1]):
                xs.append(samples(c[1]))
            else:
                with tempfile.TemporaryDirectory() as folder:
                    xs.append(fetch(c, folder))
        except Exception as e:  # noqa: BLE001
            out.append(f'FAILED {c[0]}/{c[1]}: {type(e).__name__} {str(e)[:200]}')
            xs.append(None)
    first = None
    for c, x in zip(cs, xs):
        if x is None or not len(x):
            continue
        tune, thirds, tail = told(x)
        out.append(f'{len(x) / SR:7.1f} s  off {tune[0]} cents, sure {tune[1]}, {tune[2]} notes; by thirds {thirds}; at the end {tail} | {c[0][:40]}/{c[1][-60:]}')
        e = envelope(x)
        if first is None:
            first = e
        else:
            at = beside(first, e)
            good = [p for p in at if p[3] >= .45]
            slow = float(np.median([p[2] for p in good])) if good else None
            out.append(f'          runs {slow} times as long as the first ({len(good)} of {len(at)} places found): ' + ' '.join(f'{a:.0f}>{b:.0f}x{s}({r})' for a, b, s, r in at))
    return '\n'.join(out)


def main():
    if sys.argv[1] == '--files':
        print(show(('files', [('', f) for f in sys.argv[2:]])))
        return
    part, parts = map(int, sys.argv[1:3])
    with open(os.path.join(HERE, 'pace.json'), encoding='utf-8') as f:
        jobs = json.load(f)[part - 1::parts]
    with ProcessPoolExecutor(4) as pool:
        for text in pool.map(show, jobs):
            print(text, flush=True)


if __name__ == '__main__':
    main()
