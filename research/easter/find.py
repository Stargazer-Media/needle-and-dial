#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Easter survey: what the Archive has for each station's Easter programming (the owner's go-ahead of 27 Dec 2026; Easter is
Sunday 28 March 2027), beside what the library's own surveys already hold (research/library: the old-time radio series'
own episodes, the sacred records, the Jukebox's sides, the poems, 6925's shows).

  otr        old-time radio programs with Easter, Good Friday, Palm Sunday or Holy Week in their title or description,
             whatever the series: the one-episode uploads and compilations the stations' own sets don't have
  librivox   readings with Easter in their title, subject or description, and the books known to have an Easter story in
             them (BOOKS), each with its sections
  g78        78s issued by 1926 with a title of Easter's: the hymns, The Palms, the Passion and spring songs
  classical  recordings under a Creative Commons licence or in the public domain of the music written for Holy Week and
             Easter: the Passions, Messiah, Stabat Mater, Parsifal, the Easter cantatas
  tapers     concerts played on an Easter Sunday, year by year, and of them the ones by the bands the station plays
  pirates    pirate radio's Easter shows, and Radio Caroline's first weeks (it opened at Easter 1964)
  radio      local radio and gospel programs for Easter, for KOTW
  seals      the Easter Seals' announcements and programs

    python3 research/easter/find.py      (library-survey.yml's "easter" part)

Writes research/library/easter.json.gz and easter.md, which that workflow saves. Runs on GitHub's servers, which can reach
the Archive. Nothing here is screened or chosen: what's picked is, where the lists are kept.
"""
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'library'))
import survey as library  # noqa: E402  (its requests, and its readings of an item)

library.UA = 'radio-program-survey/1.0'
search, fetch, files, item, text, lst, once = library.search, library.fetch, library.files, library.item, library.text, library.lst, library.once
FIELDS = 'identifier,title,creator,date,year,downloads,licenseurl,collection,subject'
EASTER = re.compile(r"\beaster\b(?! ?(?:island|seal))|good friday|palm sunday|holy week|resurrection|\brisen\b|crucifi|calvary|passion play|\bpassion\b|"
                    r"gethsemane|\blent\b|lenten|bunny|bunnies|\brabbit|cottontail|\blily\b|\blilies\b", re.I)
HOLY = '(easter OR "good friday" OR "palm sunday" OR "holy week" OR "holy saturday")'
OLD_RADIO = '(collection:(oldtimeradio OR radioprograms) OR subject:("old time radio" OR "oldtime radio" OR "old-time radio" OR otr OR "radio drama" OR "old radio"))'
# Books with a story or two of Easter in them, by title and writer
BOOKS = [('good stories for great holidays', 'olcott'), ('christ legends', 'lagerl*'), ('chronicles of clovis', 'saki OR munro'), ('strictly business', 'henry'),
         ('waifs and strays', 'henry'), ('bayou folk', 'chopin'), ('bishop and other stories', 'chekhov'), ('twenty-three tales', 'tolstoy'),
         ('sammie and susie littletail', 'garis'), ('peter cottontail', 'burgess'), ('why the chimes rang', 'alden'), ('children\'s hour', 'bailey'),
         ('uncle wiggily', 'garis'), ('easter', 'various'), ('christmas book', 'butterworth'), ('mother stories', 'lindsay'), ('peter rabbit', 'potter OR burgess'),
         ('robin redbreast', 'lagerl*'), ('master and man', 'tolstoy'), ('what men live by', 'tolstoy'), ('terrible meek', 'kennedy')]
SONGS = ('easter OR palms OR rameaux OR "is risen" OR "christ arose" OR resurrection OR hosanna OR crucifix OR crucifixus OR inflammatus OR "cujus animam" OR "stabat mater" OR '
         '"good friday" OR karfreitag* OR parsifal OR calvary OR ostern OR paques OR pâques OR pasqua OR pascua OR zmartwych* OR chrystus OR voskres* OR woskres* OR welykd* OR '
         'velikden OR alleluia OR alleluja OR "gates of the temple" OR "redeemer liveth" OR "happy morning" OR "regina coeli" OR "inneggiamo" OR cottontail OR bunny OR bunnies OR '
         '"easter bonnet" OR "easter parade" OR "seven last words" OR gethsemane OR "sacred head" OR "were you there" OR lilies')
WORKS = ('"easter oratorio" OR "easter cantata" OR "easter overture" OR "russian easter" OR "matthew passion" OR "matthaus passion" OR "matthäus-passion" OR "john passion" OR '
         '"johannes passion" OR "johannes-passion" OR "stabat mater" OR "seven last words" OR parsifal OR "good friday" OR "christ lag" OR messiah OR tenebrae OR "lamentations" OR '
         'miserere OR "via crucis" OR "mystery sonatas" OR "rosary sonatas" OR "regina caeli" OR "regina coeli" OR "victimae paschali" OR "cavalleria rusticana" OR "resurrection symphony" OR '
         'auferstehung OR "membra jesu" OR "o filii" OR "surrexit" OR "haec dies" OR "crucifixion" OR "gregorian chant"')


def easter(y):
    """The Gregorian Easter Sunday of a year."""
    a, b, c = y % 19, y // 100, y % 100
    d, e, f = b // 4, b % 4, (b + 8) // 25
    h = (19 * a + b - d - (b - f + 1) // 3 + 15) % 30
    i, k = c // 4, c % 4
    n = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * n) // 451
    mo, day = divmod(h + n - 7 * m + 114, 31)
    return datetime.date(y, mo, day + 1)


def row(d):
    return {'title': text(d.get('title')), 'creator': text(d.get('creator'))[:120], 'date': text(d.get('date'))[:10] or text(d.get('year')), 'downloads': d.get('downloads') or 0,
            'licenseurl': text(d.get('licenseurl')), 'collection': lst(d.get('collection'))[:4], 'subject': [text(s) for s in lst(d.get('subject'))][:8]}


def ask(label, *queries, rows=1000, pages=2):
    """Every query's results, by identifier, most downloaded first."""
    out = {}
    for q in queries:
        try:
            docs = search(q, FIELDS, rows=rows, pages=pages)
        except Exception as e:  # noqa: BLE001  (one query refused or garbled leaves the others)
            print(f'{label}: {type(e).__name__}: {e}: {q[:120]}', flush=True)
            continue
        print(f'{label}: {len(docs)} for {q[:110]}', flush=True)
        for d in docs:
            out.setdefault(d['identifier'], row(d))
    return dict(sorted(out.items(), key=lambda kv: -kv[1]['downloads']))


def read(label, found, idents, keep=lambda f: True, most=200):
    """The files of some of the items found: name, seconds and title, those keep() takes, and how many there are in all."""
    def kept(md):
        fs = files(md)
        full = once(fs) or fs  # LibriVox's are all 64 kb/s copies beside a 128: those, if there is nothing else
        return {'item': item(md), 'n': len(full), 'secs': round(sum(f['secs'] for f in full)), 'files': [[f['name'], f['secs'], f['title'], f['private']] for f in full if keep(f)][:most]}
    for i, g in fetch(idents, label, kept).items():
        found.setdefault(i, {}).update(g)


def said(f):
    return bool(EASTER.search(f['name'] + ' ' + f['title']))


def otr():
    found = ask('otr', f'mediatype:audio AND title:{HOLY} AND {OLD_RADIO}', f'mediatype:audio AND description:{HOLY} AND {OLD_RADIO}',
                f'mediatype:audio AND title:("triumphant hour" OR "son of man" OR "passion death" OR "terrible meek" OR "greatest story ever told" OR "easter seal" OR barabbas OR "no greater love") AND {OLD_RADIO}')
    named = [i for i, d in found.items() if EASTER.search(d['title'])]
    rest = [i for i in found if i not in named][:500]
    read('otr, by title', found, named[:900], most=80)
    read('otr, by description', found, rest, keep=said)
    return found


def librivox():
    lv = 'collection:librivoxaudio'
    found = ask('librivox', f'{lv} AND title:{HOLY}', f'{lv} AND subject:(easter)', f'{lv} AND description:{HOLY}', f'{lv} AND title:(resurrection OR crucifixion OR lent OR passion OR rabbit OR bunny OR cottontail)')
    for i in found:
        found[i]['by'] = 'easter'
    for t, w in BOOKS:
        for i, d in ask(f'librivox, {t}', f'{lv} AND title:("{t}") AND (creator:({w}) OR title:({w}))', rows=20, pages=1).items():
            found.setdefault(i, {**d, 'by': t})
    ids = [i for i, d in found.items() if d['by'] != 'easter' or EASTER.search(d['title'])]
    more = [i for i in found if i not in ids][:250]
    read('librivox, whole', found, ids[:400], most=400)
    read('librivox, by description', found, more, keep=said)
    return found


def g78():
    found = ask('g78', f'collection:78rpm AND title:({SONGS}) AND year:[1890 TO 1926]', 'collection:78rpm AND subject:(easter OR lent OR "holy week") AND year:[1890 TO 1926]', pages=3)
    ids = [i for i, d in found.items() if not i.startswith('loc-jukebox-')]  # the Jukebox's survey has the Library's sides
    read('g78', found, ids[:700], most=6)
    return found


def classical():
    free = 'licenseurl:(*creativecommons* OR *publicdomain*)'
    found = ask('classical', f'mediatype:audio AND {free} AND title:({WORKS})', f'mediatype:audio AND {free} AND subject:(classical OR baroque OR choral OR organ OR "sacred music") AND description:({WORKS})')
    read('classical', found, list(found)[:350], most=60)
    return found


def tapers():
    found, mine = {}, {s['a'].lower() for s in library.catalog('tapers')['s']}
    for y in range(1966, 2027):
        day = easter(y)
        for d in search(f'collection:etree AND mediatype:etree AND date:{day}', 'identifier,title,creator,date,venue,coverage,downloads,avg_rating,num_reviews', rows=500):
            found[d['identifier']] = {**row(d), 'venue': text(d.get('venue')), 'coverage': text(d.get('coverage')), 'rating': d.get('avg_rating'), 'reviews': d.get('num_reviews'), 'mine': text(d.get('creator')).lower() in mine}
    print('tapers:', len(found), 'concerts on Easter Sundays,', sum(d['mine'] for d in found.values()), 'by the bands the station plays', flush=True)
    ids = sorted(found, key=lambda i: (not found[i]['mine'], -found[i]['downloads']))

    def kept(md):
        m = md.get('metadata', {})
        return {'stream_only': text(m.get('stream_only')).lower() == 'true', 'source': text(m.get('source'))[:200], 'item': item(md),
                'files': [[f['name'], f['secs'], f['title'], f['private']] for f in once(files(md))]}
    for i, g in fetch(ids[:220], 'tapers', kept).items():
        found[i].update(g)
    return found


def pirates():
    found = ask('pirates', 'mediatype:audio AND title:(caroline) AND (date:[1964-03-01 TO 1964-06-30] OR title:1964)', 'mediatype:audio AND title:("radio caroline") AND (title:(first OR opening OR easter) OR description:("easter" OR "first broadcast" OR "28 march 1964" OR "march 28 1964"))',
                'mediatype:audio AND title:(easter) AND (subject:(pirate OR shortwave) OR title:(pirate OR 6925 OR shortwave))', 'mediatype:audio AND (title:(wbny OR "commander bunny") OR subject:("commander bunny"))')
    read('pirates', found, list(found)[:150], most=60)
    return found


def radio():
    found = ask('radio', f'mediatype:audio AND title:({HOLY[1:-1]}) AND (subject:(radio OR aircheck OR airchecks OR gospel OR bluegrass OR "southern gospel" OR "big band") OR title:(radio OR show OR aircheck OR hour)) AND NOT collection:(librivoxaudio OR oldtimeradio OR 78rpm)',
                'mediatype:audio AND (identifier:(BigBroadcastWFUV20020331Show1490Easter OR dave-jackson-dj-show-easter-72 OR HunterHillsEasterService2012 OR EasterSermonTheRestOfTheStory) OR title:("he is risen" OR "story of holy week"))',
                'mediatype:audio AND title:("lutheran hour" OR "old fashioned revival" OR "catholic hour" OR "church of the air" OR "sunrise service") AND (title:easter OR title:resurrection OR date:1937-03-28 OR date:1948-03-28)',
                'mediatype:audio AND title:("big broadcast") AND title:(easter OR 2002 OR 1997 OR 2008)')
    read('radio', found, list(found)[:300], most=40)
    return found


def seals():
    found = ask('seals', 'mediatype:audio AND (title:("easter seal" OR "easter seals") OR subject:("easter seals") OR description:("easter seal" OR "easter seals"))')
    read('seals', found, list(found)[:120], keep=lambda f: re.search(r'easter|seal|psa|spot', f['name'] + ' ' + f['title'], re.I), most=40)
    return found


def main():
    out, lines = {}, ['# Easter survey', '', 'What the Archive has for Easter, beside what the other surveys hold. The most downloaded of each kind; the rest is in easter.json.gz.', '']
    for part in (otr, librivox, g78, classical, tapers, pirates, radio, seals):
        got = part()
        out[part.__name__] = got
        lines += [f'## {part.__name__}: {len(got)} items, {sum("files" in d for d in got.values())} read', '']
        lines += [f"- {i} | {library.cell(d.get('title'), 90)} | {library.cell(d.get('creator'), 40)} | {d.get('date')} | {d.get('downloads')} | {len(d.get('files') or [])} files" for i, d in list(got.items())[:60]] + ['']
        print(json.dumps({part.__name__: len(got)}), flush=True)
        library.write('easter', out, lines)  # after each, so one that fails later leaves the rest


if __name__ == '__main__':
    main()
