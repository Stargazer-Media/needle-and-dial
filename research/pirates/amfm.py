#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""AM and FM pirates: what the Internet Archive holds for a station of their own (the README's roadmap, item 10; the owner's
go-ahead of 27 Dec 2026).

6925 keeps to shortwave, and its survey (research/numbers) read one collection whole, Pirate Radio Airchecks. The pirates
of the AM and FM dials are elsewhere too: stations that kept their own archive, shows posted for any station to air,
tapes people made in Brooklyn, London and Dublin. This looks for them by name and by the words such recordings are
described with, and then reads the ones worth a slot whole.

Runs on GitHub's servers, which can reach the Archive (library-survey.yml's pirates_ parts). Each part writes
research/library/pirates_<part>.json.gz, for a builder to read, and pirates_<part>.md, the summary:

  names     every search in SEARCHES: how many items, how many 6925's survey has read, and the rest by title
  whole_N   a share of the items research/pirates/whole.json lists, read whole: each file, its length and its day

    python3 research/pirates/amfm.py PART [SHARES]

Licences are what the uploaders marked. Nothing here is checked for rights, and nothing is picked.
"""
import gzip
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'kotw'))
import programs  # noqa: E402  (its readings of an item, and the days its files' names give)

library = programs.library  # its requests, under the user agent programs.py gives them, and where it writes

KEEP = 400  # of each search's items, the most downloaded, kept by title
FIELDS = programs.FIELDS + ',subject,description,language'
# 6925's collection, read whole already, is mostly shortwave: the searches by the words leave it out, or it would fill them
NEW = 'mediatype:audio AND NOT collection:pirateradioairchecks AND '
PIRATE = ('(pirate OR pirates OR unlicensed OR micropower OR microradio OR "micro radio" OR "free radio" OR "community radio" OR FCC)')


def any_of(*names, more=''):
    """A search for any of these phrases, wherever an item has them."""
    return 'mediatype:audio AND (' + ' OR '.join(f'"{n}"' for n in names) + ')' + (f' AND {more}' if more else '')


def said(*names, more=''):
    """The same in a title, a creator or a subject alone, for names that other things have too."""
    phrases = ' OR '.join(f'"{n}"' for n in names)
    return f'mediatype:audio AND (title:({phrases}) OR creator:({phrases}) OR subject:({phrases}))' + (f' AND {more}' if more else '')


UK = '(pirate OR "pirate radio" OR hardcore OR jungle OR garage OR rave OR grime OR london)'
# (group, what's asked for, the search)
SEARCHES = [
    # The words such recordings are described with
    ('Words', 'Pirate radio, in a title or a subject', NEW + '(title:"pirate radio" OR subject:"pirate radio" OR creator:"pirate radio")'),
    ('Words', 'Pirate radio, in a description alone', NEW + 'description:("pirate radio" OR "pirate station" OR "pirate stations" OR "radio pirate" OR "radio pirates") AND NOT title:"pirate radio" AND NOT subject:"pirate radio"'),
    ('Words', 'Micropower radio', NEW + '("micropower radio" OR "micro power radio" OR "micro-power radio" OR microradio OR "micro radio" OR "micro-radio" OR "microbroadcasting" OR "micro broadcasting" OR "micro-broadcasting" OR "micropower broadcasting" OR microbroadcaster OR microbroadcasters)'),
    ('Words', 'Unlicensed stations', NEW + '("unlicensed radio" OR "unlicensed fm" OR "unlicensed station" OR "unlicensed stations" OR "unlicensed broadcast" OR "unlicensed broadcasting" OR "unlicensed community radio" OR "unlicensed low power" OR "illegal radio" OR "illegal radio station")'),
    ('Words', 'Free radio, in a title or a creator', NEW + '(title:"free radio" OR creator:"free radio")'),
    ('Words', 'Bootleg, guerrilla and clandestine stations', NEW + '("bootleg radio" OR "guerrilla radio station" OR "guerilla radio station" OR "clandestine radio" OR "clandestine station" OR "radio bootleggers")'),
    ('Words', 'FM and AM frequencies pirates liked', NEW + '(title:("87.9 fm" OR "87.9fm" OR "fm 87.9" OR "87.7 fm" OR "1610 am" OR "1620 am" OR "am 1620" OR "1640 am" OR "1700 am" OR "1710 am") OR subject:("87.9 fm" OR "87.9fm" OR "1620 am"))'),
    ('Words', 'The FCC and the pirates', NEW + '(title:(fcc OR "federal communications commission") AND (title:(raid OR raids OR pirate OR pirates OR unlicensed OR "low power" OR microradio) OR description:(pirate OR microradio OR unlicensed)))'),
    ('Words', 'Low-power FM, the campaign for it', NEW + '("low power fm" OR lpfm OR "low-power radio" OR "prometheus radio project") AND (title:(radio OR fm OR fcc) OR subject:(radio OR lpfm))'),
    ('Words', 'Pirates, documentaries and interviews', NEW + 'title:(pirate OR pirates OR "free radio" OR microradio) AND title:(documentary OR interview OR history OR story OR feature OR report) AND (radio OR fm)'),
    # American stations
    ('United States', 'KGLR, Green Light Radio, Boulder: its own collection', 'mediatype:audio AND collection:greenlightradio'),
    ('United States', 'Boulder Free Radio, KBFR', any_of('boulder free radio', 'kbfr')),
    ('United States', 'Free Radio Santa Cruz', any_of('free radio santa cruz', 'freak radio santa cruz', 'frsc')),
    ('United States', 'Skidmark Bob and Pop Defect Radio (Santa Cruz)', any_of('pop defect radio', 'pop defect', 'skidmark bob')),
    ('United States', 'Free Radio Berkeley', any_of('free radio berkeley', 'stephen dunifer')),
    ('United States', 'Berkeley Liberation Radio', any_of('berkeley liberation radio', 'the berkeley signal', '104.1 berkeley')),
    ('United States', 'San Francisco Liberation Radio', any_of('san francisco liberation radio', 'sf liberation radio', 'richard edmondson')),
    ('United States', 'Pirate Cat Radio, San Francisco', any_of('pirate cat radio', 'piratecatradio', 'pirate cat', 'monkey man pirate')),
    ('United States', 'Radio Valencia, San Francisco', any_of('radio valencia', 'radiovalencia')),
    ('United States', 'Mutiny Radio, San Francisco', any_of('mutiny radio', 'mutinyradio')),
    ('United States', 'FCC Free Radio, San Francisco', any_of('fcc free radio', 'fccfreeradio')),
    ('United States', 'Other Bay Area stations', any_of('radio libre san francisco', 'free radio oakland', 'oakland free radio', 'radio free oakland', 'free radio san jose', 'radio watson', 'west county free radio', 'free radio fresno', 'excellent radio', 'radio free monterey')),
    ('United States', 'Radio Mutiny, Philadelphia', any_of('radio mutiny', 'west philadelphia pirate radio')),
    ('United States', 'Steal This Radio and other New York microradio', any_of('steal this radio', 'lower east side pirate radio', 'steal this radio 88.7')),
    ('United States', 'New York and Yonkers pirates, by call letters', any_of('wkov', 'wxmn', 'wsex', 'wfsr', 'wfat', 'wcpr', 'wgor', 'whot brooklyn', 'whot pirate', 'kpf 941', 'kpf-941', 'wenj', 'nine fm', 'stereo 9', 'allan weiner', 'hank hayes', more='(pirate OR pirates OR yonkers OR brooklyn OR unlicensed)')),
    ('United States', 'Radio Newyork International', any_of('radio newyork international', 'radio new york international')),
    ('United States', "New York's pirates, by place", 'mediatype:audio AND (title:("new york" OR brooklyn OR bronx OR queens OR harlem OR nyc OR flatbush OR yonkers) OR subject:(brooklyn OR bronx OR harlem OR flatbush OR nyc OR "new york")) AND ("pirate radio" OR "pirate station" OR "pirate stations" OR "pirate fm" OR "unlicensed radio")'),
    ('United States', 'WBAD, Brooklyn', any_of('wbad', more='(radio OR fm OR pirate OR "hip hop")')),
    ('United States', "Brooklyn's sound map and David Goren", any_of('david goren', 'brooklyn pirate radio', 'pirate radio sound map', 'pirate radio map')),
    ('United States', 'Radio Free Allston and Boston', any_of('radio free allston', 'allston brighton free radio', 'allston-brighton free radio', 'boston pirate radio', 'touch fm boston', 'touch 106.1', 'steve provizer')),
    ('United States', 'Radio Free Brattleboro and Vermont', any_of('radio free brattleboro', 'rfb brattleboro')),
    ('United States', 'Free Radio Austin and Kind Radio', any_of('free radio austin', 'radio free austin', 'kind radio', 'radio one austin', 'austin free radio', 'annie st radio', 'free radio kaos', 'kaos radio austin')),
    ('United States', 'Smooth and Demented Show, Austin', any_of('smooth & demented', 'smooth and demented', 'el demento')),
    ('United States', 'Black Liberation Radio and Human Rights Radio, Springfield, Illinois', any_of('black liberation radio', 'human rights radio', 'kantako', 'mbanna kantako', 'zoom black magic')),
    ('United States', 'Beat Radio, Minneapolis', any_of('beat radio', more='(minneapolis OR minnesota OR "alan freed" OR 97.7 OR pirate)')),
    ('United States', 'Knoxville First Amendment Radio, KFAR', any_of('knoxville first amendment radio', 'kfar knoxville', 'first amendment radio')),
    ('United States', 'Radio Free Cascadia and Eugene', any_of('radio free cascadia', 'cascadia free radio', 'free radio eugene')),
    ('United States', "Seattle's pirates and the WTO's", any_of('studio x', 'voices of occupied seattle', 'free seattle radio', 'black ball radio', 'y2wtko', 'seattle pirate radio', 'radio free seattle', 'pirate radio seattle', more='(radio OR pirate OR wto)')),
    ('United States', 'Free Radio Olympia', any_of('free radio olympia', 'olympia pirate radio')),
    ('United States', 'San Diego', any_of('free radio san diego', 'pirate radio san diego', 'san diego pirate radio', 'sdpr', 'radio free san diego')),
    ('United States', 'KBLT and Los Angeles', any_of('kblt', 'sue carpenter', 'silver lake pirate radio', 'radio clandestina', 'los angeles pirate radio', 'kill radio', 'echo park pirate', more='(radio OR pirate)')),
    ('United States', 'Phoenix and Tucson', any_of('radio limbo', 'free radio tucson', 'making waves', 'bill dougan', 'radio free phoenix', more='(pirate OR tucson OR phoenix OR microradio)')),
    ('United States', 'WSQT, Direct Action Radio, Washington', any_of('wsqt', 'direct action radio')),
    ('United States', "Tampa's and Florida's", any_of('87x', 'party pirate', 'lutz community radio', 'tampa pirate', 'miami pirate', 'florida pirate radio', 'free radio gainesville', 'radio free miami', 'bass pirate', 'orlando pirate radio', more='(radio OR pirate OR fm)')),
    ('United States', 'Chicago', any_of('redline radio', 'radio free chicago', 'chicago pirate radio', 'radio free pilsen', 'free radio chicago', 'guerrilla love radio', 'neighborhood public radio', 'the public square radio')),
    ('United States', 'Cleveland, Detroit, Pittsburgh and the Midwest', any_of('grid radio', 'radio free detroit', 'detroit pirate radio', 'free radio pittsburgh', 'pittsburgh pirate radio', 'radio free kansas', 'free radio lawrence', 'radio free milwaukee', 'free radio milwaukee', 'free radio ann arbor', 'radio free ann arbor', 'free radio columbus', 'radio free indiana')),
    ('United States', 'The South', any_of('radio free memphis', 'free radio memphis', 'radio free nashville', 'radio free asheville', 'free radio asheville', 'radio free carrboro', 'free radio richmond', 'radio free richmond', 'radio free atlanta', 'free radio atlanta', 'radio free new orleans', 'radio free lubbock', 'radio free houston', 'radio free dallas', 'free radio dallas')),
    ('United States', 'The West', any_of('radio free portland', 'free radio portland', 'portland pirate radio', 'subterradio', 'radio free santa fe', 'free radio santa fe', 'radio free taos', 'radio free moscow', 'free radio boulder', 'denver pirate radio', 'radio 1190 pirate', 'free radio tacoma', 'radio free humboldt', 'humboldt free radio', 'free radio arcata')),
    ('United States', "Burning Man's stations", any_of('burning man information radio', 'bmir', 'radio free burning man', 'burning man radio', 'playa radio', 'shouting fire')),
    ('United States', 'Protest and camp stations', any_of('occupy radio', 'indymedia radio', 'free radio youth', 'rise up radio', 'radio free babylon', 'mobile pirate radio', 'convention pirate radio', more='(pirate OR unlicensed OR microradio OR transmitter OR "free radio")')),
    ('United States', 'Campus and bedroom pirates', NEW + '(title:(dorm OR bedroom OR basement OR "high school" OR teenage OR homemade) AND (title:("radio station" OR "pirate radio" OR "bootleg radio") OR subject:"pirate radio"))'),
    ('United States', "Pirates' tapes of the 1960s to the 80s", NEW + '("pirate radio" OR "bootleg radio" OR "underground radio station" OR "free radio") AND (title:(1966 OR 1967 OR 1968 OR 1969 OR 1970 OR 1971 OR 1972 OR 1973 OR 1974 OR 1975 OR 1976 OR 1977 OR 1978 OR 1979 OR 1980 OR 1981 OR 1982 OR 1983 OR 1984 OR 1985 OR 1986 OR 1987 OR 1988 OR 1989) OR date:[1966-01-01 TO 1989-12-31])'),
    ('United States', 'Radio Moshiach and other religious pirates', any_of('radio moshiach', 'radio moshiach & redemption', '1710 am', 'radio moshiach and redemption')),
    # Canada
    ('Canada', 'Canadian pirates', any_of('tree frog radio', 'radio free tofino', 'radio free vancouver', 'free radio toronto', 'toronto pirate radio', 'montreal pirate radio', 'canadian pirate radio', 'radio ongniaahra', 'star ray tv', 'human rights radio toronto', 'secwepemc radio', 'radio libre montreal')),
    # Britain
    ('Britain', "London's pirates", NEW + '("london pirate radio" OR "london pirate" OR "pirate radio london" OR "uk pirate radio" OR "uk pirate" OR "british pirate radio" OR "land based pirate" OR "land-based pirate")'),
    ('Britain', 'Rave, jungle and hardcore stations by name', said('kool fm', 'rude fm', 'don fm', 'weekend rush', 'eruption fm', 'dream fm', 'pulse fm', 'centreforce', 'sunrise fm', 'fantasy fm', 'dance fm', 'touchdown fm', 'defection fm', 'innocence fm', 'unity fm', 'rush fm', 'green apple fm', 'lightning fm', 'format fm', 'chillin fm', 'conflict fm', 'destiny fm', 'ruud awakening', 'pressure fm', 'origin fm', 'origin unknown fm', 'react fm', 'flex fm', 'wax fm', 'shine fm', 'energy fm', 'stomp fm', 'pure fm', 'force fm', more=UK)),
    ('Britain', 'Garage and grime stations by name', said('rinse fm', 'deja vu fm', 'dejavu fm', 'freek fm', 'upfront fm', 'magic fm', 'ice fm', 'delight fm', 'heat fm', 'raw mission', 'raw blaze', 'raw uk', 'girls fm', 'mission fm', 'mac fm', 'london underground fm', 'y2k fm', 'supreme fm', 'erotic fm', 'bassline fm', 'passion fm', 'taste fm', 'major fm', 'axe fm', 'shine 87.9', 'sub fm', 'react 99.7', more=UK)),
    ('Britain', 'Soul and reggae pirates by name', said('kiss fm', 'lwr', 'london weekend radio', 'horizon radio', 'jfm', 'solar radio', 'radio invicta', 'dread broadcasting corporation', 'dbc', 'station fm', 'galaxy radio', 'genesis fm', 'vibes fm', 'roots fm', 'powerjam', 'peoples community radio link', 'pcrl', 'starpoint radio', 'studio fm', 'time radio', 'tkr', 'twr', 'fame fm', 'faze one', more='(pirate OR pirates OR "pirate radio")')),
    ('Britain', 'Land-based rock and free radio stations', any_of('radio jackie', 'thameside radio', "alice's restaurant radio", 'alices restaurant radio', 'radio free london', 'phoenix radio london', 'south london radio', 'andromeda radio', 'radio merseywaves', 'storeton community radio', 'radio julie', 'radio kaleidoscope', 'london transmitter of independent radio', 'britain radio', 'our radio london', 'network 21', 'breakfast pirate radio', 'radio concord', 'radio aardvark', more='(pirate OR pirates OR "free radio" OR 1970s OR 1980s OR unlicensed)')),
    ('Britain', 'The regions', any_of('radio 4a', 'interference fm', 'savage yet tender', 'fantasy fm sheffield', 'sheffield community radio', 'dream fm leeds', 'love energy radio', 'leeds pirate radio', 'bristol pirate radio', 'birmingham pirate radio', 'manchester pirate radio', 'nottingham pirate radio', 'liverpool pirate radio', 'sting fm', 'pcrl birmingham', 'fresh fm birmingham', 'southside fm', 'the superstation orkney', 'brighton pirate radio', 'piratology')),
    ('Britain', 'Rave, jungle, garage and grime off the air', NEW + '(subject:("pirate radio" OR pirate) AND subject:(jungle OR hardcore OR rave OR garage OR grime OR "drum and bass" OR "drum & bass" OR dubstep OR "acid house"))'),
    ('Britain', 'Pirate radio adverts', any_of('pirate radio adverts', 'pirate radio ads', 'pirate radio commercials')),
    # Ireland
    ('Ireland', "Ireland's pirates", NEW + '("irish pirate radio" OR "irish pirate" OR "dublin pirate" OR "cork pirate" OR "irish radio pirates" OR "pirate radio in ireland" OR "irish pirate radio archive" OR ("pirate radio" AND (ireland OR dublin OR irish OR cork OR limerick OR galway OR waterford)))'),
    ('Ireland', 'Irish stations by name', said('radio nova', 'sunshine radio', 'sunshine 101', 'q102 dublin', 'radio dublin', 'big d radio', 'ard dublin', 'alternative radio dublin', 'energy 103', 'energy power 103', 'boyneside radio', 'radio leinster', 'eri cork', 'south coast radio', 'radio west mullingar', 'radio carousel', 'telstar radio', 'capitol radio dublin', 'southside radio', 'abc waterford', 'radio laois', 'kiss fm monaghan', 'nova park', more='(ireland OR irish OR dublin OR cork OR pirate OR waterford OR monaghan)')),
    # The rest of Europe
    ('Europe', "Amsterdam's free stations", any_of('radio patapoe', 'patapoe', 'vrije keyser', 'vrije keijser', 'radio 100 amsterdam', 'radio dood', 'radio got', 'staalplaat radio', 'dfm rtv', 'wps1 amsterdam', more='(radio OR amsterdam)')),
    ('Europe', 'Dutch pirates', any_of('etherpiraat', 'etherpiraten', 'piratenzender', 'piratenzenders', 'geheime zender', 'piratenmuziek', 'middengolf piraat', 'middengolfpiraat', 'middengolf', 'medium wave pirate', 'mw pirate', 'am pirate')),
    ('Europe', 'Italian, French and German free radio', any_of('radio alice', 'radio libera', 'radio libere', 'radios libres', 'radio libre 1981', 'radio verte fessenheim', "lorraine coeur d'acier", 'radio dreyeckland', 'radio freies wendland', 'piratensender', 'radio tomate', 'radio onda rossa', more='(pirate OR pirata OR pirates OR 1976 OR 1977 OR 1978 OR 1979 OR 1980 OR 1981 OR "radio libre" OR "radio libera" OR piratensender OR "freies radio")')),
    # Offshore AM after the 1960s, and stations by name
    ('Offshore', 'Laser 558', any_of('laser 558', 'laser558', 'laser hot hits', 'laser 730')),
    ('Offshore', 'Radio Caroline after 1968', any_of('radio caroline', more='(1972 OR 1973 OR 1974 OR 1975 OR 1976 OR 1977 OR 1978 OR 1979 OR 1980 OR 1983 OR 1984 OR 1985 OR 1986 OR 1987 OR 1988 OR 1989 OR 1990)')),
    ('Offshore', 'Radio Northsea, Seagull, Atlantis and Mi Amigo', any_of('radio northsea', 'radio north sea international', 'radio noordzee', 'radio seagull', 'radio atlantis', 'radio mi amigo', 'radio monique')),
    ('Offshore', 'Voice of Peace', any_of('voice of peace', more='(radio OR abie OR nathan OR ship OR offshore)')),
    ('Offshore', 'Radio Hauraki', any_of('radio hauraki', 'hauraki pirates')),
    ('Offshore', 'Offshore radio, any', NEW + '("offshore radio" OR "offshore pirate" OR "radio ship" OR "pirate ship radio")'),
    # The rest of the world
    ('Elsewhere', 'Australia and New Zealand', any_of('australian pirate radio', 'pirate radio melbourne', 'pirate radio sydney', 'radio draft resistance', '3dr melbourne', 'new zealand pirate radio')),
    ('Elsewhere', 'Rebel stations of Latin America', any_of('radio venceremos', 'radio farabundo marti', 'radio rebelde', 'radio insurgente')),
    ('Elsewhere', 'Japan, mini FM', any_of('mini fm', 'mini-fm', 'tetsuo kogawa', 'radio home run')),
]
# Stations' own collections that say they had no licence: the Archive's collections, not its items
COLLECTIONS = ('mediatype:collection AND (title:(radio OR fm OR am) OR subject:(radio OR fm)) AND (description:(pirate OR pirates OR unlicensed OR micropower OR microradio OR "micro radio" OR "free radio" OR "without a license" OR "low power") '
               'OR title:(pirate OR "free radio" OR liberation OR mutiny) OR subject:("pirate radio" OR "free radio" OR microradio))')


def known():
    """The items 6925's survey read whole (research/numbers/details.py)."""
    with gzip.open(os.path.join(os.path.dirname(HERE), 'numbers', 'details.json.gz'), 'rt', encoding='utf-8') as f:
        return set(json.load(f)['items'])


def kept(r):
    """An item as the lists keep it: programs.py's row, then its subjects, its language and the start of what it says of itself."""
    return [*programs.row(r)[1:], [library.text(s)[:40] for s in library.lst(r.get('subject'))][:10], library.text(r.get('language'))[:12], library.text(r.get('description'))[:300]]


def names():
    """Every search, by group, and the items they find that 6925's survey hasn't read."""
    old, items, searches, sections = known(), {}, {}, []
    L = ['# AM and FM pirates: what the Archive has, searched for by name', '',
         "Stations with no licence on the AM and FM dials, and recordings of them, for a station of their own. A name can find things that aren't the station, so the titles are there to tell. \"Read\" are the items 6925's survey has read "
         'whole already (research/numbers). Nothing is read whole here, checked for rights or picked.', '',
         f'| Group | What | Items | Read | New (of the {KEEP} most downloaded) | GB | Years | Most downloaded of the new |', '|---|---|---|---|---|---|---|---|']
    for group, label, q in SEARCHES:
        try:
            n, docs = library.found_count(q), library.search(q, FIELDS, rows=KEEP)
        except Exception as e:  # noqa: BLE001  (a query the Archive refuses: say so and go on)
            searches[label] = {'group': group, 'query': q, 'error': f'{type(e).__name__}: {e}'[:200]}
            L.append(f'| {group} | {label} | error: {library.cell(searches[label]["error"], 80)} | | | | | |')
            continue
        ids = [d['identifier'] for d in docs]
        new = [i for i in ids if i not in old]
        items.update((d['identifier'], kept(d)) for d in docs if d['identifier'] not in old)
        rows = [programs.row(d) for d in docs if d['identifier'] not in old]
        searches[label] = {'group': group, 'query': q, 'found': n, 'read': len(ids) - len(new), 'items': new}
        L.append(f'| {group} | {label} | {n:,} | {len(ids) - len(new)} | {len(new)} | {sum(r[5] for r in rows) / 1000:,.1f} | {programs.years(rows)} | {"; ".join(library.cell(r[1], 50) for r in rows[:3])} |')
        sections += ['', f'## {label} ({group})', '', f'{n:,} items. The 25 most downloaded that are new:', '', '| Item | Title | Creator | Date | MB | Licensed | Collections |', '|---|---|---|---|---|---|---|']
        sections += [f'| {r[0]} | {library.cell(r[1], 70)} | {library.cell(r[2], 30)} | {r[3]} | {r[5]:,.0f} | {"yes" if r[6] else ""} | {", ".join(r[7][:2])} |' for r in rows[:25]]
        print(f'{label}: {n} items, {len(new)} new', flush=True)
        time.sleep(library.PAUSE)
    cols = [[c['identifier'], library.text(c.get('title'))[:120], library.text(c.get('description'))[:400], int(c.get('item_size') or 0)] for c in library.search(COLLECTIONS, 'identifier,title,description,item_size', rows=500)]
    sections += ['', '## Collections that say they had no licence', '', '| Collection | Title | What it says |', '|---|---|---|', *(f'| {c[0]} | {library.cell(c[1], 60)} | {library.cell(c[2], 200)} |' for c in cols)]
    L += ['', f'{len(items):,} items in all, each counted once.']
    library.write('pirates_names', {'searches': searches, 'items': items, 'collections': cols}, L + sections)


def whole(n, shares):
    """One share of the items whole.json lists, each read whole: its files, their lengths, their days, and whether the radio can play them."""
    with open(os.path.join(HERE, 'whole.json'), encoding='utf-8') as f:
        ids = [i for i in dict.fromkeys(json.load(f))][n - 1::shares]
    got = library.fetch(ids, f'pirates_whole_{n}', programs.read_whole)
    t = programs.tally(list(got.values()))
    library.write(f'pirates_whole_{n}', {'items': got}, [f'# AM and FM pirates, read whole, share {n} of {shares}', '', f'{t["items"]:,} items, {t["errors"]} with an error, {t["stream_only"]} stream-only, {t["licensed"]} licensed; {t["episodes"]:,} files, {t["hours"]:,} hours.'])


def main(args):
    part, shares = (args + ['', ''])[:2]
    if part == 'names':
        names()
    elif part.startswith('whole_') and part[6:].isdigit() and shares.isdigit() and 1 <= int(part[6:]) <= int(shares):
        whole(int(part[6:]), int(shares))
    else:
        sys.exit('which part? names, or whole_N and how many shares there are')


if __name__ == '__main__':
    t0 = time.time()
    main(sys.argv[1:])
    print(f'{time.time() - t0:.0f} s', flush=True)
