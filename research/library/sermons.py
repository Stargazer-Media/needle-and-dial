#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""What the preachers say on the Gramophone's sermon records, before any of them airs.

A record's title says little of a sermon ("Need of Prayer", "Mysteries"), its label can call a comic turn one, and the
Archive has a few in two or three transfers, one of them cleaner than the others. So the records in
research/library/sermons.json are heard right through by a speech recognizer, and each one's words, how loud its noise is
under its voice, and how much of the highs a transfer kept are printed as a line of JSON (research/spots/old.py's, which
did the same for the old commercials).

    python3 research/library/sermons.py      # library-survey.yml's listen_sermons part

It hears those with no date yet under "heard". Once they've been read, that's the day to put there. The words go to the
run's log and nowhere else. Runs on GitHub's servers, which can reach the Archive and the recognizer's model. Needs
ffmpeg and requirements/listen.txt.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'spots'))


def records():
    """Every record listed that hasn't been heard yet, those that air, those kept for a holiday, the readings, the songs
    and those left out: [(item, file, seconds), ...]."""
    with open(os.path.join(HERE, 'sermons.json'), encoding='utf-8') as f:
        lists = json.load(f)
    return [(r['i'], r['f'], r['d']) for name in ('air', 'season', 'readings', 'songs', 'out') for r in lists[name] if not r.get('heard')]


if __name__ == '__main__':
    import old
    old.hear(records())
