#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Records the stations' weather (docs/weather.md): each station's reports (weather/KEY.md), read by its own announcer in
the voice that reads its IDs (tools/voices/scripts.txt), at the news's loudness and rate. A report is a paragraph, read as
the news's are (tools/voices/package.py read_out), with a seed from its voice and words, so one recorded again reads the
same. Its file is named by its station, its day and its content.

With --keep, a report the branch already has, recorded from its copy as it stands, stays as it is, file and all
(tools/weather/shelf.py), unless --again asks for a new one; and so does a recording that's on the air or in a week
drafted, though its copy has changed since.

Runs in a GitHub Action, a job a station (.github/workflows/weather.yml), which can reach Kokoro's weights on Hugging
Face, and writes OUT/<file>.mp3 and OUT/KEY.json: each day's report, the date it's about, its text and its copy's hash, its
file, its length and where its voice starts and ends. tools/weather/listen.py then hears each one against its text.

  python3 tools/weather/record.py OUT --only rocket[,saddle] [--days 2027-01-11..2027-01-17] [--keep DIR] [--again]
"""
import argparse, hashlib, json, os, shutil, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'voices'))
sys.path.insert(0, HERE)
import reports  # noqa: E402
import shelf  # noqa: E402
from audition import SR, log  # noqa: E402
from package import level, read_out, voiced  # noqa: E402

RATE = '64k'
NOTE = "A station's weather as recorded by tools/weather/record.py, by the day it airs, for tools/weather/approve.py to put on the air."


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--only', default='', help='the stations, by key, separated by commas (default: every one with weather)')
    ap.add_argument('--days', help="2027-01-11..2027-01-17, or days separated by commas (default: every day of the copy the branch keeps)")
    ap.add_argument('--keep', metavar='DIR', help='the branch as it is (shelf.py get): its recordings of the copy as it stands are kept')
    ap.add_argument('--again', action='store_true', help='record every report again, whatever the branch has')
    a = ap.parse_args()
    copies = {}
    for key in list(filter(None, a.only.split(','))) or reports.stations():
        c, bad = reports.read(key)
        if bad:
            sys.exit('\n'.join([f'weather/{key}.md:'] + bad))
        copies[key] = c
    os.makedirs(a.out, exist_ok=True)
    t0, kokoro, asked = time.time(), None, set(reports.days_of(a.days)) if a.days else None
    for key, c in copies.items():
        v = reports.voices()[key]
        have = shelf.recorded(a.keep, key, c) if a.keep and not a.again else {}
        m = {'note': NOTE, 'voice': v['voice'], 'days': {}}
        for day, d in c['days'].items():
            if day not in asked if asked else day < shelf.first_day():
                continue
            if day in have:
                m['days'][day] = have[day]
                shutil.copyfile(os.path.join(a.keep, have[day]['file']), os.path.join(a.out, have[day]['file']))
                continue
            if kokoro is None:  # the model, once a report needs recording
                import soundfile as sf
                from model import Kokoro
                kokoro = Kokoro()
            audio = read_out(kokoro, d['text'], v['voice'], v['call'], {**v['pron'], **c['pron']})
            wav, mp3 = os.path.join(a.out, f'{key}-{day}.wav'), os.path.join(a.out, f'{key}-{day}.mp3')
            sf.write(wav, audio, SR)
            raw = level(wav, mp3, RATE)
            os.remove(wav)
            with open(mp3, 'rb') as f:
                name = f'wx-{key}-{day}-{hashlib.sha256(f.read()).hexdigest()[:10]}.mp3'
            os.replace(mp3, os.path.join(a.out, name))
            m['days'][day] = {'as': d['as'], 'file': name, 'text': d['text'], 'copy': reports.hash_of(c, day), 'seconds': round(len(audio) / SR, 2),
                              'voice': voiced(os.path.join(a.out, name)), 'raw_lufs': round(raw, 1), 'made': kokoro.made}
            log(f"  {key} {day}: {m['days'][day]['voice'][1]:.1f} s")
        if a.keep:  # what's on the air, or in a week drafted, from copy since changed
            for f in shelf.still_named(a.keep, key):
                shutil.copyfile(os.path.join(a.keep, f), os.path.join(a.out, f))
        with open(os.path.join(a.out, key + '.json'), 'w', encoding='utf-8') as f:
            json.dump(m, f, ensure_ascii=False, indent=1)
        ends = [e['voice'][1] for e in m['days'].values()]
        log(f"{key}: {len(ends)} reports, {sum(1 for day in m['days'] if day in have)} of them kept" + (f', {min(ends):.1f} to {max(ends):.1f} s' if ends else ''))
    log(f'done in {time.time() - t0:.0f} s')


if __name__ == '__main__':
    main()
