#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""A trial, for the log alone, before the older series are heard: how fast the recognizer is a stretch at a time and several at
once, and whether the times it gives words tell two copies of one recording from two performances of its script."""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'kotw'))
import alike  # noqa: E402
import clearer  # noqa: E402
import hear  # noqa: E402
import listen  # noqa: E402

TWO = [('Suspense', '1943-05-25', '1945-09-06'), ('Suspense', '1943-08-03', '1944-06-15'), ('The Whistler', '1946-01-14', '1951-01-07'), ('The Whistler', '1946-03-25', '1949-08-07'),
       ('Yours Truly, Johnny Dollar', '1951-07-11', '1954-01-05'), ('The Lone Ranger', '1938-10-26', '1951-06-06'), ('Dragnet', '1953-03-29', '1956-04-03'), ('Let George Do It', '1951-04-23', '1952-08-25')]


def pairs():
    on = clearer.every()
    out = [(f'{n} {a} and {b}', *(next((e['i'], e['f'], e['secs']) for e in on[n] if e['d'] == d) for d in (a, b))) for n, a, b in TWO]
    swaps = [(n, r) for by in clearer.read(clearer.SWAPS)['year'].values() for n, rows in by.items() for r in rows]
    return out + [(f'ONE: {n} {r[1][-40:]}', tuple(r[:3]), tuple(r[3:6])) for n, r in swaps[::len(swaps) // 8][:8]]


def by_each(ears, xs):
    out = []
    for x in xs:
        said, _ = ears.model.transcribe(x, language='en', beam_size=1, condition_on_previous_text=False, word_timestamps=True)
        out.append([(w.start, w.word) for s in said for w in s.words or ()])
    return out


def at_once(batch, xs):
    import numpy as np
    clips, starts, now = [], [], 0
    for x in xs:
        starts.append(now)
        secs = len(x) / listen.SR
        clips += [{'start': now + t, 'end': now + min(t + 30, secs)} for t in range(0, int(secs), 30)]
        now += secs
    said, _ = batch.transcribe(np.concatenate(xs), language='en', beam_size=1, word_timestamps=True, clip_timestamps=clips, batch_size=len(clips))
    out = [[] for _ in xs]
    for s in said:
        for w in s.words or ():
            k = max(n for n, start in enumerate(starts) if w.start >= start - 0.01)
            out[k].append((w.start - starts[k], w.word))
    return out


def main():
    from faster_whisper import BatchedInferencePipeline
    ears = listen.Listener()
    batch, spent = BatchedInferencePipeline(model=ears.model), {'each': 0.0, 'at once': 0.0, 'words alone': 0.0}
    for name, *two in pairs():
        got = {'each': [], 'at once': []}
        for i, f, secs in two:
            try:
                xs = [hear.stretch(i, f, 0, hear.OPENING, listen.SR), hear.stretch(i, f, float(secs) * 0.5, hear.MIDDLE, listen.SR)]
            except Exception as e:  # noqa: BLE001
                print('FAILED', i, f, str(e)[:100])
                break
            for how, run in (('each', lambda: by_each(ears, xs)), ('at once', lambda: at_once(batch, xs)), ('words alone', lambda: [ears.hear(x)[0] for x in xs])):  # noqa: B023
                t = time.time()
                said = run()
                spent[how] += time.time() - t
                if how in got:
                    got[how].append(said)
        print(f'\n## {name}')
        for how, its in got.items():
            if len(its) < 2:
                continue
            for part, (a, b) in enumerate(zip(*its, strict=True)):
                line = []
                for few in (False, True):  # every number of the words, and a sketch's alone
                    alike.NUMBERS = 40 if few else 100000
                    x, y = (dict(zip(*alike.timed(ws), strict=True)) for ws in (a, b))
                    both = [(x[n], y[n]) for n in x if n in y]
                    line.append(f"{len(both)} of {min(len(x), len(y))} {alike.pace(both)}")
                print(f"  {how:8s} {('opening', 'middle')[part]:8s} words {len(a)} {len(b)} | all: {line[0]} | sketch: {line[1]}")
        if len(got['each']) == 2:
            print('  EACH', ' '.join(w.strip() for _, w in got['each'][0][1])[:300], '\n  ONCE', ' '.join(w.strip() for _, w in got['at once'][0][1])[:300], flush=True)
    print({k: round(v, 1) for k, v in spent.items()}, 'seconds')


if __name__ == '__main__':
    main()
