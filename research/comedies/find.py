#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""What the Archive has of the comedies Laugh Line lacked (series.json), whoever posted them; or, with --classics, of the
series the other old-time radio stations lacked (research/classics/series.json).

For each series, the uploads its names find (search): the sets chosen from them (sets), and every item of the radio index's
whose title opens as the index opens that series' (index), an item a broadcast. Of each it keeps its title and, for every
recording in it four minutes long or longer, the file's name, seconds, kb/s and tags, where the dates are when a name
hasn't one: one file of each recording, the MP3 its uploader sent or the one the Archive made of a lossless original.
Left out: an item only its uploader can play, and the podcasts, whose copies open with their hosts.

    python3 research/comedies/find.py      (library-survey.yml's "comedies" part, and "classics" with --classics)

Writes research/library/comedies.json.gz and comedies.md, or classics', which that workflow saves; copies.py reads the first. Runs where
the Archive can be reached: about 9,000 items, one after another, so a couple of hours.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'library'))
import copies  # noqa: E402
import survey as library  # noqa: E402  (its requests)

library.UA = 'radio-program-survey/1.0'
SHORTEST = 240  # seconds: less is a commercial, a theme or a clip
TITLE = {'comedies': 'The comedies Laugh Line lacked', 'classics': 'The classics Whodunit, Midnight, Rocket and Prairie lacked'}[copies.WHICH]


def seconds(f, files):
    """A file's length, in seconds. The Archive takes some for twice as long as they are, at half their bit rate: then the
    length of the Ogg copy it made of the file says so, or half an hour's program is down as an hour's. Where it made none,
    the bit rate the file's format names may, for one down as over 45 minutes."""
    secs = library.secs_of(f.get('length'))
    ogg = next((library.secs_of(o.get('length')) for o in files if o.get('name') == str(f['name'])[:-4] + '.ogg'), 0)
    if secs and ogg and 1.9 < secs / ogg < 2.1:
        return ogg
    rate = re.match(r'(\d+)Kbps MP3$', str(f.get('format') or ''))
    return secs / 2 if secs > 2700 and rate and 1.8 < int(rate[1]) / (float(f.get('size') or 0) * 8 / secs / 1000 or 1) < 2.2 else secs


def seconds(f, files):
    """A file's length, in seconds. The Archive takes some for twice as long as they are, at half their bit rate: then the
    length of the Ogg copy it made of the file says so, or half an hour's program is down as an hour's. Where it made none,
    the bit rate the file's format names may, for one down as over 45 minutes."""
    secs = library.secs_of(f.get('length'))
    ogg = next((library.secs_of(o.get('length')) for o in files if o.get('name') == str(f['name'])[:-4] + '.ogg'), 0)
    if secs and ogg and 1.9 < secs / ogg < 2.1:
        return ogg
    rate = re.match(r'(\d+)Kbps MP3$', str(f.get('format') or ''))
    return secs / 2 if secs > 2700 and rate and 1.8 < int(rate[1]) / (float(f.get('size') or 0) * 8 / secs / 1000 or 1) < 2.2 else secs


def recordings(md):
    """An item's recordings: [[file, seconds, kb/s, title, performer, album, comment]], the tags it has, one file of each."""
    if library.text(md['metadata'].get('access-restricted-item')).lower() == 'true' or any('podcast' in str(c) for c in library.lst(md['metadata'].get('collection'))):
        return {'left out': 'restricted, or a podcast'}
    best = {}
    for f in md.get('files', []):
        name = str(f.get('name') or '')
        if not name.lower().endswith('.mp3') or f.get('private'):
            continue
        small = name.lower().endswith('_64kb.mp3')
        rank = 0 if f.get('source') == 'original' and not small else 1 if f.get('format') == 'VBR MP3' else 3 if small else 2
        track = re.sub(r'(?:_vbr|_64kb|_128kb|_256kb|_320kb)?\.mp3$', '', name, flags=re.I)
        if track not in best or rank < best[track][0]:
            best[track] = (rank, f)
    out = []
    for _, f in best.values():
        secs = seconds(f, md['files'])
        if secs >= SHORTEST:
            tags = [library.text(f.get(k)) for k in ('title', 'creator', 'album', 'comment')]
            while tags and not tags[-1]:
                tags.pop()
            out.append([str(f['name']), round(secs), round(float(f.get('size') or 0) * 8 / secs / 1000), *tags])
    return {'title': library.text(md['metadata'].get('title')), 'files': out}


def main():
    items, lines = {}, []
    for name, cfg in copies.series().items():
        found = {}
        for q in cfg['search']:
            for d in library.search(f'title:("{q}") AND mediatype:audio', 'identifier,title,collection', rows=9999):  # all at once: a page at a time, a few are missed between two
                found[d['identifier']] = library.text(d.get('title'))
        opens = re.compile('|'.join(f'(?:{x[0]})' for x in cfg['index']), re.I)
        want = [i for i, t in found.items() if copies.INDEX.match(i) and opens.match(t)] + list(cfg['sets'])
        got = library.fetch([i for i in dict.fromkeys(want) if i not in items], name, recordings)
        items.update({i: x for i, x in got.items() if x.get('files')})
        bs = copies.broadcasts(name, cfg, items)
        best = [max(c['k'] for c in b['c']) for b in bs]
        years = sorted(b['d'][:4] for b in bs if b['d'])
        lines.append(f"| {name} | {len(found)} | {len(cfg['sets'])} | {len(bs)} | {years[0] + '–' + years[-1] if years else ''} | {sum(1 for b in bs if not b['d'])} | "
                     f"{sum(k >= 96 for k in best)} | {sum(48 <= k < 96 for k in best)} | {sum(max(c['s'] for c in b['c']) for b in bs) / 3600:.0f} |")
        library.write(copies.WHICH, {'items': items}, ['# ' + TITLE, '', 'What the Archive has of each: the uploads its name finds, the sets read of them, and the broadcasts in those and in the '
                      "radio index's items, with how many have a copy of 96 kb/s or more, or of 48 to 95.", '', '| Series | Uploads | Sets | Broadcasts | Years | No date | 96+ kb/s | 48–95 | Hours |',
                      '|---|---|---|---|---|---|---|---|---|', *lines])


if __name__ == '__main__':
    main()
