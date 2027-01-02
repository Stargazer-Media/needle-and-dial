#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""The Dutch station's recordings: every upload that items.json lists, read whole from the Internet Archive.

The pirates that broadcast in Dutch: Radio Veronica, Radio Mi Amigo, Radio Monique and the other ships, an island and the
stations on land. The search for them (1 January 2027) went by station, by DJ and by who posted them, as one search of the
Archive gives only its most downloaded. Two collectors have most of them, "Oldies45" the ships and "Otto de Ruig Jr" the
land, and both still add to theirs: a new search is worth it every few months.

  python3 research/dutch/survey.py        writes research/library/dutch_whole.json.gz, which tapes.py reads, and its summary

Each file with its length and whether the radio can play it, as research/pirates/amfm.py keeps 558's. It asks archive.org
alone, for about five minutes. Nothing here is checked for rights.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'kotw'))
import programs  # noqa: E402  (its readings of an item)

library = programs.library


def main():
    with open(os.path.join(HERE, 'items.json'), encoding='utf-8') as f:
        groups = json.load(f)['items']
    got = library.fetch(list(dict.fromkeys(i for ids in groups.values() for i in ids)), 'dutch_whole', programs.read_whole)
    lines = ['# The Dutch station’s recordings, read whole', '', '| Of | Uploads | Files | Hours |', '|---|---|---|---|']
    for name, ids in groups.items():
        t = programs.tally([got[i] for i in ids])
        lines.append(f'| {name} | {t["items"]} | {t["episodes"]:,} | {t["hours"]:,} |')
    library.write('dutch_whole', {'items': got}, lines)


if __name__ == '__main__':
    main()
