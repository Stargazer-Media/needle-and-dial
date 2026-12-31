# SPDX-License-Identifier: MPL-2.0
"""558's tapes: which pirate ship each recording is of, when it was made, and who is on it, read from its file's name.

The collectors who posted them name a tape by its day, its hours and its DJs ("1977 03 22 Tue 1412-1514 R Caroline (259m) -
Ed Foster, James Ross"), each collector in a way of their own. What the names get wrong, and what they leave out, is in
fixes.json, by item and file. The hours are London's: names that go by Holland's clock are set to it (hollands, london).

Read by build.py, from the items amfm.py read whole (research/library/pirates_whole_*.json.gz). Caroline, Northsea and
Atlantis were in Dutch for part of the day; those programs stay with the rest of each ship's until they have a station of
their own, and are marked (nl), so that they can be moved to it. The stations that were in Dutch alone, Veronica, Mi Amigo
and Monique, wait for it. Nothing is left out for what is said on it (all three the owner's calls, 27 Dec 2026).
"""
import datetime
import glob
import gzip
import json
import os
import re
import zoneinfo

HERE = os.path.dirname(os.path.abspath(__file__))
LIBRARY = os.path.join(os.path.dirname(HERE), 'library')
SHORTEST = 1200  # seconds: a shorter tape isn't a program
WITHIN, MOSTLY = 0.85, 0.6  # how much of a tape has to be in another for that one to stand for both, and for one to speak for the other

# Each station: its name, where it broadcast from by the years it did (the last year of each), and the line that introduces
# it on the air (tools/voices/scripts.txt, from).
FORT = 'from a fort in the Thames Estuary'
STATIONS = {
    'atlanta': ('Radio Atlanta', [(9999, 'aboard the Mi Amigo')]),
    'caroline': ('Radio Caroline', [(1969, 'the 1960s'), (1971, 'aboard the Mebo II'), (1982, 'aboard the Mi Amigo'), (9999, 'aboard the Ross Revenge')]),
    'north': ('Radio Caroline North', [(9999, 'off the Isle of Man')]),
    'south': ('Radio Caroline South', [(9999, 'aboard the Mi Amigo')]),
    'london': ('Radio London', [(9999, 'aboard the Galaxy')]),
    'invicta': ('Radio Invicta', [(9999, FORT)]),
    'king': ('KING Radio', [(9999, FORT)]),
    'sutch': ('Radio Sutch', [(9999, FORT)]),
    'city': ('Radio City', [(9999, FORT)]),
    'essex': ('Radio Essex', [(9999, FORT)]),
    '390': ('Radio 390', [(9999, FORT)]),
    '270': ('Radio 270', [(9999, 'off the Yorkshire coast')]),
    'scotland': ('Radio Scotland', [(9999, 'aboard the Comet')]),
    'england': ('Swinging Radio England', [(9999, 'aboard the Laissez Faire')]),
    'britain': ('Britain Radio', [(9999, 'aboard the Laissez Faire')]),
    '355': ('Radio 355', [(9999, 'aboard the Laissez Faire')]),
    'northsea': ('Radio Northsea International', [(9999, 'aboard the Mebo II')]),
    'seagull': ('Radio Seagull', [(9999, 'aboard the Mi Amigo')]),
    'atlantis': ('Radio Atlantis', [(9999, 'aboard the Jeanine')]),
    'laser': ('Laser 558', [(9999, 'aboard the Communicator')]),
    'hits': ('Laser Hot Hits', [(9999, 'aboard the Communicator')]),
}

# Not the ships: other stations, tributes, and the ships' names on something else
OTHERS = re.compile(r'\bbbc\b|\brsl\b|capital|luxembourg|\bnord\b|mercur|\bsyd\b|delmare|del mare|donna|\bvara\b|\bnos\b|veronica|monique|\bvrijheid|tros\b|\bvoo\b|hollandfm|\bkro\b|avro\b|radio 538|10 ?gold|10 ?fm|'
                    r'nationaal|arrow|zondag|zaterdag|kilt|kyw|\bkol\b|wabc|wmca|wls\b|cklw|swing(?!ing| session)|medway|condor|hilversum|city sound|essex 19[89]|essex 200|\bwatts\b|tribute|jackie|benelux|\bbrt\b|euroradio|\bkhj\b|kfrc|'
                    r'beaconsfield|satellite|\bastra\b|on cable|3xy|new ?york ?int|radio one', re.I)
ALL_DUTCH = re.compile(r'mi[ _]?-?amigo|\b819\b', re.I)  # stations of the same ships with no service in English
# The Dutch services of the same ships, by their DJs and their words: Caroline's and Atlantis's, then Northsea's
DUTCH = re.compile(r'ad ?roberts|luikinga|de ?vries|hudson|de ?wit\b|hoogland|herman[ _]?de|schipper|wekker|scheepsplaat|expresso|toorn ?vliet|baken|boolen|gangboord|tussen|keuken|laatste|van ?dam|verhoof|'
                   r'van landschoot|nederlands|mi ?-?amigo.*(joop|bart|frans|norbert|peter van)|gerard|vd zee|loonstra|paul severs|keezer|maasbach|oud en nieuw|sinterklaas|jeremy ?ben|mike ?storm|paul ?dubois|jan ?[pt]ro+st|erik ?beekman|ferry|test nl|\bton |theo|'
                   r'leo |dutch|belg|vlaams|ronny|gijs|nl time|verzoek|eli prins|van kapellen', re.I)
NORTHSEA_DUTCH = re.compile(r'ferry|maat|steenbergen|goot|berk\b|ten hooge|holland\b|de graaf|draa?i?y?er|van veen|jacobs|leo |nico|joost|gerard|gerritsen|hans |lex |tineke|\bjan\b|vd |van d|de vries|nederlands|dutch|smulders|'
                            r'hogendoorn|harmsen|noordzee|zuidema|kees|mulder|pierre|luikinga|klaas|vaessen|rob out|chiel|montagne|bart van|hugo|meyer|wegman|mosterd|johan maasbach|toporkest|driesen|arno\b|ton |haico|piet|cor |'
                            r'nl\b|donker|hollandse|poelman|van duin|bouwens|van amstel', re.I)
NORTHSEA_ENGLISH = re.compile(r'archer|crispian|merike|merrick|west\b|mckenzie|beirens|ross\b|allen|day\b|mitchell|tremaine|muldoon|slate|rod?gers|\bcsj\b|kent|quirk|ballantyne|cooper|stuart|allan\b|kayne|\bmay\b|anderson|davis|eden|gill|banks|layne|sean|noakes|hall\b|curtis|'
                              r'palmer|service|goes dx|english|stewart|stevens|sutcliffe|thomas|chicago|wells|terry|jay\b|scott|duncan|johnson|gibson|power|victor pelli|jingles|test|kidd|lodge|dee\b|bannister|dawn|carl|adcroft', re.I)
SIXTIES = [(r'\b270\b', '270'), (r'\b390\b', '390'), (r'\bcity\b', 'city'), (r'england|\bsre\b', 'england'), (r'britain', 'britain'), (r'atlanta', 'atlanta'), (r'scotland', 'scotland'),
           (r'sutch', 'sutch'), (r'invicta', 'invicta'), (r'\b355\b', '355'), (r'\bking\b', 'king'), (r'essex|bbms', 'essex')]

# The DJs, as their names are spelled, and how the collectors spell them
DJS = {
    'Andy Archer': r'andy ?archer|\barcher\b', 'James Ross': r'james ?ross', 'Tony Allan': r'tony ?all[ae]n', 'Stuart Russell': r'st[ue]w?art ?russ?ell?|nigel ?harris', 'Mark Lawrence': r'mark ?la[wu]rence|\blawrence\b', 'Graham Gill': r'graham ?gill|\bgill\b',
    'John Anthony': r'john ?anthony', 'Johnny Jason': r'johnn?(?:y|ie) ?jason|\bJJ\b', 'Alan West': r'all?an ?west', 'Roger Mathews': r'roger ?matt?hews', 'Samantha Dubois': r'samantha|\bellen\b', 'Don Allen': r'don ?allen',
    'Mike Ross': r'mike ?ross|mike and sh', 'Steve England': r'steve ?england', 'Tom Hardy': r'tom ?hardy', 'Simon Barrett': r'simon ?barr?[ea]tt?|\bbarratt\b|barrett owen', 'David Rogers': r'dav(?:e|id) ?rod?gers|\bmckenzie-rogers',
    'Brian McKenzie': r'brian ?ma?c ?kenzie|\bmckenzie\b', 'Robb Eden': r'robb? ?eden|\beden\b', 'Roger Day': r"roger ?'?(?:twiggy)?'? ?day", 'Bob Noakes': r'bob ?noakes|\bnoakes\b', 'Carl Mitchell': r'carl ?mitchell?|^RNI \d+ +MITCHELL',
    'Brian Anderson': r'brian ?anderson', 'Norman Barrington': r'norman ?barr?ington|(?<!mike )\bbarrington\b', 'Robin Banks': r'robin ?banks', 'Robin Adcroft': r'robin ?adcroft|\badcroft\b', 'Paul Dean': r'paul ?dean', 'Brandy Lee': r'brandy ?lee',
    'Tom Anderson': r'tom ?anderson', 'Paul Alexander': r'paul ?alexander', 'David Lee Stone': r'dav(?:e|id) ?lee ?stone', 'Charlie Wolf': r'charlie ?wolfe?', 'Rick Harris': r'rick? ?harris', 'Martin Fisher': r'martin ?fis?c?her',
    'Stevie Gordon': r'steve?i?e? ?gordon', 'Stevi Merike': r'stevi?e? ?mer+i[ck]+e?|merrick', 'Mark Wesley': r'mark ?wesley|mark ?slate', 'Brian Martin': r'brian ?martin', 'Mike Stevens': r'mike ?stevens|(?<!gary )\bstevens\.|\.stevens\b', 'Dave Owen': r'dave ?owen',
    'Mike Hagler': r'mike ?hagg?ler', 'Andrew Turner': r'andrew ?turner', 'Paul Jackson': r'paul ?jackson', 'Jonathan Day': r'jonathan ?day', 'Tommy Rivers': r'to(?:mm|n)y *rivers', 'Robbie Dale': r'rob+ie ?d(?:a|u)[lk]e',
    'Spangles Muldoon': r'(?:spang[le]+s|sp\.) ?m[au]ldoon|muldoon|chris ?cary', 'Steve Kent': r'steve ?kent', 'Martin Kayne': r'martin ?kayne|\bkayne\b', 'Kenny Everett': r'kenny ?everett|kenny (?:&|and) cash', 'Dave Cash': r'(?:&|and) cash',
    'Jessie Brandon': r'jess?ie ?brandon', 'Larry Tremaine': r'tr[ae]mai?y?n?e?', 'Steven Bishop': r'ste(?:v|ph)en ?bisc?hop', 'Dick Palmer': r'dick ?palmer', 'Chris Carson': r'chris ?carson', 'Richard Thompson': r'richard ?thompson',
    'David Sinclair': r'david ?sin ?clair', 'Peter Haze': r'peter? ?ha[yz]es?|\bhaze\b', 'Johnnie Walker': r'johnn?(?:y|ie) ?walker', 'John Lewis': r'john ?lewis', 'Johnny Lewis': r'johnny ?lewis',
    'Erin Kelly': r'erin ?kelly', 'Tom Lodge': r'tom ?lodge', 'Roger Kent': r'roger ?kent', 'Terry Davis': r'terry ?davis', 'Craig Novack': r'craig ?nova[ck]+', 'John Leeds': r'john ?leeds', 'John Mair': r'john ?(?:b ?)?m[ea]i?y?[iy]?e?r',
    'Jeff Bolan': r'[gj]eo?ff ?bolan|bowland', 'Dennis King': r'dennis ?king', 'Chris Elliott': r'chris ?ell?iott?', 'Duncan Johnson': r'duncan ?johnson', 'Horst Reiner': r'horst ?reiner',
    'Steve Masters': r'steve ?masters', 'Liz West': r'liz *west', 'Tony Blackburn': r'tony ?blackbu?rn', 'Keith Hampshire': r'keith ?hampshire', 'Jay Jackson': r'jay ?jackson', 'Crispian St. John': r'crispian|\bCSJ\b',
    'John Peel': r'john ?peel', 'Paul May': r'paul ?may', 'Jim Perry': r'jim ?perry', 'Blake Williams': r'blake ?williams', 'Barry Everitt': r'barry ?ever[ei]tt', 'Andy Anderson': r'andy ?anderson',
    'Emperor Rosko': r'rosko|the emperor', 'Bob Stewart': r'bob ?stewart', 'Tommy Vance': r'tommy ?vance', 'Dave Dennis': r'dave ?dennis', 'Steve Young': r'steve ?young', 'Peter Chicago': r'peter ?chicago', 'Graham Webb': r'graham ?webb',
    'Nick Richards': r'nick ?richards', 'Hans Parker': r'hans ?parker', 'Dave Asher': r'dave ?asher', 'Grant Benson': r'grant ?benson', 'Robin Ross': r'robin ?ross', 'Ron Dolman': r'ron ?dolman', 'Nigel Elgin': r'nigel ?elgin',
    'David Brown': r'david ?brown', 'Val Stark': r'val ?stark', 'Caroline Simmons': r'caroline ?simmons', 'Steve Conway': r'steve ?conway', 'Neil Francis': r'neil ?francis', 'John Denny': r'john ?denny', 'Ian Anderson': r'\bian ?anderson',
    'Chuck Blair': r'chuck ?blair', 'Gary Stevens': r'gary ?stevens', 'Tony Kirk': r'tony ?kirk', 'Neil Gates': r'neil ?gates|neilgates', 'Dickie Allen': r'dickie ?all[ae]n', 'Dave Richards': r'dave ?richards', 'Peter Clark': r'peter ?clarke?',
    'Caroline Martin': r'caroline ?martin', 'Keith Lewis': r'keith ?lewis', 'Tony Prince': r'tony ?prince', 'Mike Ahern': r'mike ?ahern', 'Simon Dee': r'simon ?dee', 'Jack Spector': r'spector', 'Don Stevens': r'don ?stevens',
    'Michael Lloyd': r'michael ?lloyd', 'Michael Lindsay': r'(?:mi|ni)(?:chael|ke) ?linds[ae]y', 'Paul Kaye': r'paul ?kayn?e', 'Pete Drummond': r'pete ?drummond', 'Ed Stewart': r'ed ?stewart|stewpot', 'Rusty Allen': r"rusty'? ?allen",
    'Christopher Clark': r'christopher ?clarke?', 'Edward Cole': r'edward ?cole|ecole', 'Lee Gilbert': r'lee ?gilbert|lgilbert', 'Stephen West': r'stephen ?west', 'Paul Burnett': r'paul ?burnett', 'Mike Hayes': r'mike ?hayes',
    'Bob Snyder': r'bob ?snyder', 'Peter Bowman': r'peter ?bowman', 'Tony Windsor': r'tony ?windsor', 'Holly Michaels': r'holly ?michaels', 'Dave Chaney': r'dave ?chaney', 'Ed Foster': r'ed ?foster|\.foster|foster\b', 'Roger Scott': r'roger ?scott',
    'Dave Lee Travis': r'dave ?lee ?travis', 'Jerry Leighton': r'jerry ?leighton', 'Tony Monson': r'tony ?m[ao]nson', 'Bruce Holland': r'bruce ?holland', "Ron O'Quinn": r"ron ?o'? ?quinn", 'Mark West': r'mark ?west\b', 'Ross Randell': r'ross ?randell?',
    'D.L. Bogart': r'd\.? ?l\.? ?bogart', 'Jane Ballantyne': r'jane ?ball', 'Rob Day': r'rob ?day', 'Debbie England': r'debbie', 'Derek Jones': r'derek ?jones', 'John Harding': r'john ?harding', 'Tina Richardson': r'tina ?rich',
    'Susan Woodcock': r'susan ?wood', 'Lesley Smith': r'lesley ?smith', 'Ann Smithson': r'ann ?smith', 'Steve Mitchell': r'steve ?mitchell', 'Bob Scott': r'bob ?scott', 'Paul Kramer': r'paul ?kramer', 'Glenn Adams': r'glenn? ?adams',
    'John Tyler': r'john ?tyler', 'Kevin Turner': r'kevin ?turner', 'Judy Murphy': r'judy ?murphy', 'Chris Kennedy': r'chris ?kennedy', 'Ian Palmer': r'ian ?palmer', 'Rob Harrison': r'rob ?harrison', 'Dave Farrell': r'dave ?farrell',
    'Susan Charles': r'su[sz]an(?:ne)? ?charles', 'Marti Wright': r'mart[iy] ?wright', 'Peter Philips': r'peter ?phill?ips', 'Tony Peters': r'tony ?peters', 'K.C.': r'- KC\b', 'Dave Windsor': r'dave ?windsor', 'Brian Allen': r'brian ?allen', 'Peter King': r'peter ?king', 'Michael Dean': r'michael ?dean',
    'Chuck Cannon': r'chuck ?cannon', 'Graham Kaye': r'gra(?:ha|e)me? ?kaye?\b', 'Peter Zonneveld': r'peter ?zonneveld', 'Micky Mercer': r'mick(?:e?y)? ?m[eö]r[cs]+e[ry]', 'Keith Skues': r'keith ?skues', 'Ricky Jones': r'ricky ?jones', 'Hannibal': r'hannibal', 'A.J. Beirens': r'b(?:ei|ie)rens|axel john|\brni aj\b', 'David Andrews': r'david ?andrews',
    'Dave England': r'dave ?england', 'Jim Murphy': r'jim ?murphy', 'Mike Lennox': r'mike ?lennox', 'Mark Roman': r'mark ?roman', 'Arnold Layne': r'\blayne\b', 'Louise Quirk': r'louise ?quirk', 'Steve King': r'steve ?king\b', 'Roger Kirk': r'roger ?kirk', 'Carl Kingston': r'\bkingston\b', 'Mark Stuart': r'mark ?stuart', 'Ray Cooper': r'ray ?cooper', 'Mike Barrington': r'mike ?barrington', 'Scott Shannon': r'scott ?shannon',
    'Brian Richards': r'brian ?richards', 'Greg Warren': r'greg ?warren', 'Dave Gilbee': r'dave ?gilbee', 'Bud Ballou': r'bud ?ballou', 'Freddie Beare': r'fredd?ie ?bear', 'Tom Edwards': r'tom ?edwards', 'Screaming Lord Sutch': r'lord ?sutch',
    'Dixie Peach': r'dixie ?peach', 'Tony Gareth': r'tony ?gareth', 'Bryan Vaughan': r'bryan ?vaughan', 'Guy Hamilton': r'guy ?hamilton', 'Larry Dean': r'larry ?dean', 'Jerry Smithwick': r'jerry ?smithwick',
    'Phil Mitchell': r'phil ?mitchell', 'Dave Simmons': r'dave ?simmons', 'Dave Gregory': r'dave ?gregory', 'Johnny Dwyer': r'johnny ?dwyer', 'Ray Warner': r'ray ?warner', 'Alan Simons': r'alan ?simons', 'Michael Benjamin': r'michael ?benn?jamin|michael ?bejamin', 'Jonell Pernula': r'jonell', 'Rick Dane': r'rick ?dane', 'Christopher Moore': r'christopher ?moore',
    'Carl Conway': r'carl ?conway', 'Dianne': r'\bdianne\b', 'Ian MacRae': r'ian ?macrae', 'Richard Park': r'richard ?park', 'Paul McKenna': r'paul ?mckenna', 'Paul Graham': r'paul ?graham', 'Steve Phillips': r'steve ?phillips',
    'Stewart Ross': r'stewart ?ross', 'Mighty Joe Young': r'mighty ?joe', 'Jeff Davis': r'jeff ?davis', 'Johnny Flux': r'johnny ?flux', 'Alexander Dee': r'alexander ?dee', 'Simon West': r'simon ?west', 'Mark Summers': r'mark ?summers',
    'Jerry Blavat': r'geeter', 'Johnny Jackson': r'johnny ?jackson', 'Tom the Cook': r"tom the cook|'Tom'", 'Peter Brian': r'peter ?br[iy]an', 'Dennis Jason': r'dennis ?jason', 'Mike Lloyd': r'mike ?lloyd', 'Gary Courtney': r'gary ?courtney', 'Mike Raven': r'mike ?raven', 'Phil Hayton': r'phil ?hayton', 'Bill Reid': r'bill ?re[ei]ds?\b', 'Stephen Ladd': r'ste(?:ph|v)en ?ladd', 'Roger Keene': r'roger ?keene', 'Ed Moreno': r'ed ?moreno',
}
# And those of the Dutch services
IN_DUTCH = {
    'Ferry Maat': r'ferry ?maat', 'Leo van der Goot': r'\bgoot\b', 'Nico Steenbergen': r'steenbergen', 'Peter Holland': r'peter ?holland', 'Joost den Draaijer': r'den ?dra+i?[jy]?i?er|de draiier', 'Jan van Veen': r'van ?veen',
    'Tony Berk': r'tony ?berk', 'Hans ten Hooge': r'ten ?hoo?ge', 'Joost Verhoeven': r'joost ?verhoeven', 'Karel Prior': r'karel ?prior', 'Marc van Amstel': r'van ?amstel', 'Ted Bouwens': r'bouwens', 'Gerard Smit': r'gerard ?smit',
    'Mart Smeets': r'mart ?smeets', 'Hans Molenaar': r'molenaar', 'Erik Post': r'erik ?post', 'Johan Maasbach': r'maasbach', 'Ad Roberts': r'ad ?roberts', 'Rob Hudson': r'rob ?hudson', 'Will Luikinga': r'luikinga',
    'Paul de Wit': r'paul ?de ?wit', 'Johan Visser': r'johan ?visser', 'Marc Jacobs': r'marc ?jacobs', 'Herman de Graaf': r'herman[ _]?de[ _]?graaf', 'Peter de Vries': r'peter ?de ?vries', 'Tom van der Velde': r'tom ?v(?:d|an ?der) ?velde',
    'René van Elst': r'van ?elst', 'Dominee Toornvliet': r'toorn ?vliet', 'Joop Verhoof': r'joop ?verhoof', 'Gerard van der Zee': r'(?:vd|van ?der) ?zee\b', 'Lion Keezer': r'l(?:eo|io)n ?keezer', 'Peter van Dam': r'peter ?van ?dam',
    'Tony Houston': r'tony ?houston', 'Adriaan van Landschoot': r'landschoot', 'Mike Moorkens': r'moorkens', 'Luk van Kapellen': r'kapellen', 'Rob Ronder': r'rob ?ronder', 'Eli Prins': r'eli ?prins',
    'Mike Storm': r'mike ?storm', 'Jeremy Bender': r'jeremy ?bender', 'Paul Dubois': r'paul ?dubois', 'Jan Troost': r'jan ?[pt]ro+st',
}
IN_BOTH = {'Tom Hardy', 'Richard Thompson', 'Steven Bishop', 'Stevie Gordon'}  # Caroline's DJs of 1979 who had shows in either language
DJS = {who: re.compile(p, re.I) for who, p in (DJS | IN_DUTCH).items()}
# What a tape is of, where its name says: the first two that match go in its title
SHOWS = [
    (r'dik ?voor ?mekaar', 'the Dik Voormekaar Show'), (r'driemaster', 'Driemaster'), (r'kop ?op', 'Kop Op'), (r'doorsnee', 'Doorsnee Noordzee'), (r'buitengaats', 'Buitengaats'), (r'wekker ?radio', 'Wekkerradio'),
    (r'top[ -]?500\D{0,12}0*(\d{1,3})-0*(\d{1,3})', r'the Top 500, \1 to \2'), (r'top[ -]?500', 'the Top 500'), (r'top 100 album|top albums?|album chart|lp ?(?:top|chart)', 'the album chart'), (r'personal top', 'a listener’s Personal Top 30'),
    (r'perfumed garden', 'The Perfumed Garden'), (r'flashback ?6?7?', 'Flashback 67'), (r'sunday joint', 'The Sunday Joint'), (r'country time', 'Country Time'), (r'countdown', 'the countdown'), (r'club request', 'the Club Request Hour'),
    (r'request', 'requests'), (r'big band', 'big bands'), (r'magic motown', 'Magic Motown'), (r'rockin.? america', 'Rockin’ America Top 30'), (r'snapp?,? crackle|snack crackle', 'Snap, Crackle and Pop'), (r'blast off', 'Blast Off'),
    (r'rebound', 'the Rebound Show'), (r'ns?gdx|goes dx|dx party|- dx', 'Northsea Goes DX'), (r'in ?concert', 'In Concert'), (r'skyline', 'Skyline'), (r'fab 40', 'the Fab 40'), (r'top[ -]?(15|20|30|40|50)(?!\d)', r'the Top \1'), (r'toppers', 'the hits'),
    (r'ship tour|tour round|tour of the ship', 'a tour of the ship'), (r'tenth birthday', 'the tenth birthday'), (r'(?:1|first) year celeb', 'the first birthday'), (r'new ?year', 'New Year’s Eve'),
    (r'x-?mas|christmas', 'Christmas'), (r'(?:first|1e) ?show ?back|first show back', 'back on the air'), (r'(?:first|1e) show', 'a first show'), (r'(?:final|last) (?:live )?show', 'a last show'),
    (r'first (?:day|evening)', 'the first day'), (r'(?:final|last) ?(?:day|hours?|broadcast)', 'the last day'), (r'sinking', 'the ship in trouble'), (r'closing due|force 1?\d', 'a storm'), (r'raid', 'the raid'), (r'hijack', 'the hijack'), (r'in trouble', 'the ship in trouble'), (r'stormy? weather|rough storm', 'stormy weather'), (r'on deck', 'live on deck'), (r'reopening', 'back on the air'), (r'opening|opens', 'the opening'), (r'clos(?:es|ing|e)\b', 'the closing'),
    (r'news reports', 'in the news'), (r'world service', 'the World Service'), (r'roadshow', 'the Caroline Roadshow'), (r'true story', 'the true story'), (r'14th birthday', 'the fourteenth birthday'), (r'hitback', 'Hitback'),
    (r'dinner ?at ?8', 'Dinner at Eight'), (r'saturday night at', 'Saturday Night at Nine'), (r'swing session', 'Swing Session'), (r'serenade', 'Serenade'), (r'lunchbreak', 'Lunchbreak'), (r'melody fair', 'Melody Fair'),
    (r'memory lane', 'Memory Lane'), (r'my kind of music', 'My Kind of Music'), (r'from me to you', 'From Me to You'), (r'jim reeves', 'the Jim Reeves show'), (r'spotlight', 'Spotlight'), (r'coffee', 'Request and Coffee'),
    (r'noon ?show', 'the noon show'), (r'late,? late show|latelateshow', 'the Late, Late Show'), (r'breakfast', 'the breakfast show'), (r'beatles', 'The Beatles'), (r'religious', 'a sermon'), (r'non ?-?stop|continuous', 'nonstop music'),
    (r'gangboord', 'Gangboord'), (r'baken ?16', 'Baken 16'), (r'scheepsplaat', 'Scheepsplaat'), (r'schoon ?schip', 'Schoon Schip'), (r'verzoek', 'requests'), (r'top[ -]?100', 'the Top 100'),
    (r'\btests?\b|test ?(?:trans|broad|met|uit|program)', 'a test transmission'),
]
SHOWS = [(re.compile(p, re.I), n) for p, n in SHOWS]
# and of one whose name gives neither a DJ nor a show
LOOSE = [(re.compile(p, re.I), n) for p, n in ((r'various dj', 'The DJs in turn'), (r'\bassy dj', 'Assorted DJs'), (r'\bassy\b|assorted|\bvarious\b|masters from|airchecks|air checked', 'Assorted recordings'),
                                               (r'maintenance', 'Maintenance on the ship'), (r'changeover', 'A change of DJs'), (r'silence', 'After thirteen days of silence'))]


def whole():
    """Every item amfm.py read whole, by its identifier, and the few 6925 had besides (moved.json)."""
    with open(os.path.join(HERE, 'moved.json'), encoding='utf-8') as f:
        out = json.load(f)['items']
    for path in sorted(glob.glob(os.path.join(LIBRARY, 'pirates_whole_*.json.gz'))):
        with gzip.open(path, 'rt', encoding='utf-8') as f:
            out.update(json.load(f)['items'])
    return out


def fixes(kind):
    """The corrections made by hand (fixes.json), a station's: 'item/file' to what is wrong with it."""
    with open(os.path.join(HERE, 'fixes.json'), encoding='utf-8') as f:
        return json.load(f)[kind]


def _day(y, m, d):
    try:
        x = datetime.date(y, m, d)
    except ValueError:
        return None
    return x if datetime.date(1964, 3, 1) <= x <= datetime.date(1991, 6, 30) else None


DATES = [(re.compile(p), order) for p, order in (
    (r'(?<!\d)(\d\d?)[-_. ](\d\d?)[-_. ](19[6-9]\d)(?!\d)', 'dmy'), (r'(?<!\d)(19[6-9]\d)[-_. ](\d\d)[-_. ](\d\d)(?!\d)', 'ymd'), (r'(?<!\d)(19[6-9]\d)(\d\d)(\d\d)(?!\d)', 'ymd'),
    (r'(?<!\d)([6-9]\d)\.(\d\d)\.(\d\d)(?!\d)', 'ymd'), (r'(?<!\d)(\d\d?)\.(\d\d?)\.([6-9]\d)(?!\d)', 'dmy'), (r'(?<!\d)([0-3]\d)([01]\d)(19[6-9]\d)(?!\d)', 'dmy'),
    (r'(?<!\d)(\d\d?) (\d\d?) ([67]\d)(?!\d)', 'dmy'), (r'(?<!\d)([6-9]\d)(0[1-9]|1[0-2])([0-3]\d)(?!\d)', 'ymd'), (r'(?<!\d)(\d\d?)-(1[3-9]|2\d|3[01])-(6\d)(?!\d)', 'mdy'))]


def dated(name):
    """The day a name gives, the first in it, and where in the name it ends."""
    found = []
    for pattern, order in DATES:
        for m in pattern.finditer(name):
            y, mo, d = (int(m.group(order.index(k) + 1)) for k in 'ymd')
            day = _day(y + 1900 if y < 100 else y, mo, d)
            if day:
                found.append((m.start(), m.start() - m.end(), m.end(), day))
    return (min(found)[3], min(found)[2]) if found else (None, 0)


MONTHS = [re.compile(p) for p in (r'(?<!\d)(?P<y>19[6-9]\d)[-_. ](?P<m>0[1-9]|1[0-2])[-_. ](?:00|XX|xx)(?!\d)', r'(?<!\d)00[-_. ]?(?P<m>0[1-9]|1[0-2]) ?[-_. ]?(?P<y>19[6-9]\d)(?!\d)',
                                  r'(?<!\d)(?P<y>[6-9]\d)\.(?P<m>0[1-9]|1[0-2])\.00(?!\d)', r'(?<![\d.])(?P<m>0?[1-9]|1[0-2])\.(?P<y>[67]\d)(?![\d.])')]


def about(name):
    """The month or the year of a tape whose name doesn't give its day: YYYY-MM or YYYY, or '' where it gives neither, or
    more than one year."""
    name = re.sub(r'\.mp3$', '', name, flags=re.I)
    m = next((m for p in MONTHS if (m := p.search(name))), None)
    if m:
        return ('19' + m['y'])[-4:] + f"-{int(m['m']):02d}"
    years = set(re.findall(r'(?<!\d)(19[67]\d|198\d|1990)(?!\d)', name))
    return years.pop() if len(years) == 1 else ''


HOURS = re.compile(r'(?<!\d)([0-2]?\d)[:.]?([0-5]\d)\s?[+ ]*(?:-|to|_|tot)\s?\+?([0-2]?\d)[:.]?([0-5]\d)(?!\d)')


AMSTERDAM, LONDON = zoneinfo.ZoneInfo('Europe/Amsterdam'), zoneinfo.ZoneInfo('Europe/London')
OFF_HOLLAND = {'northsea', 'caroline', 'seagull', 'atlantis'}  # the stations whose ships lay off its coast
CROSSED = datetime.date(1974, 8, 30)  # the day Caroline's ship came over to the English side
DUTCH_CLOCK = re.compile(r'superb quality', re.I), re.compile(r'^G\d{4}')  # how two collectors name tapes of Caroline's that go by Holland's clock after that day too, the second into 1979
WEEKDAY = re.compile(r'\b(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun)\b')  # a name with it is a careful collector's
PIECES = re.compile(r'\bplus\b|\bassy\b|assorted|various', re.I)  # a tape of several shows, whose day and hours say little of a copy's


def clock(name, at, secs):
    """The hours a name gives after its day, minutes from midnight, where they fit the tape's length; the end can be past 24:00."""
    for m in HOURS.finditer(name[at:]):
        a, b = int(m.group(1)) * 60 + int(m.group(2)), int(m.group(3)) * 60 + int(m.group(4))
        if a >= 1440 or b > 1440:
            continue
        b += 1440 if b <= a else 0
        if abs((b - a) - secs / 60) <= max(15, 0.3 * (b - a)):
            return [a, b]
    return None


def hollands(key, name, day, nl):
    """Whether the hours in a tape's name are Holland's. The ships off its coast kept its time: their DJs gave it, and their
    tapes are named by it. Caroline's English DJs went over to London's when the ship crossed (CROSSED), but not her
    Dutch ones, nor two of the collectors. (Checked against the time the DJs give, into 1984, and the shifts in the station's
    own schedules of 1974 to 1980, offshoreradio.co.uk. fixes.json has the odd ones: "clock".)"""
    if key not in OFF_HOLLAND or day.year < 1971:
        return False
    return key != 'caroline' or day < CROSSED or bool(nl) or any(p.search(name) for p in DUTCH_CLOCK[:1 if day.year > 1979 else 2])


def london(day, when, hours):
    """A tape's day and hours by London's clock, from Holland's: an hour ahead in winter from 31 October 1971, and from 1977
    for most of the summer too, when Holland put its clocks forward as well."""
    noon = datetime.datetime.combine(day or datetime.date.fromisoformat(when + '-15'), datetime.time(12))
    if noon.replace(tzinfo=AMSTERDAM).utcoffset() == noon.replace(tzinfo=LONDON).utcoffset():
        return day, hours
    late = hours[0] < 60  # the hour after midnight there was the day before here
    return day and day - datetime.timedelta(days=late), [h - 60 + 1440 * late for h in hours]


def station(ident, name, day):
    """The station a tape is of (a key of STATIONS), or None: another's."""
    name = name.replace('_', ' ')
    if OTHERS.search(name) or re.search(r'(?<!\d)20[0-2]\d(?!\d)', re.sub(r'\d{4}\s?[-to]+\s?\d{4}', '', name)):
        return None
    year, ours = day.year if day else 0, re.search('caroline', name, re.I)
    if ALL_DUTCH.search(name) and not ours:
        return None
    if re.search('laser', name, re.I) or ident.startswith('laser-'):
        return 'hits' if (year or int(about(name)[:4] or 0)) >= 1986 else 'laser'
    if re.search('seagull', name, re.I):
        return 'seagull'
    if re.search('atlantis', name, re.I):
        return None if year > 1974 or 'spokenletter' in name else 'atlantis'
    if (re.search(r'(?<![a-z])rni(?![a-z])|\brci\b|northsea|north sea|noordzee', name, re.I) or re.match(r'rni[-_ ]', ident, re.I)) and not (0 < year < 1970 or re.search(r'caroline int|\(caroline\)', name, re.I)):
        return 'northsea'
    if day and year <= 1967 and not ours and re.search(r'big ?l\b|\blondon\b|peel|perfumed', name, re.I):
        return 'london'
    other = next((key for p, key in SIXTIES if 0 < year <= 1968 and not ours and re.search(p, name, re.I)), None)
    if other or not (ours or re.search(r'\bcar\b|\bcar[ _-]?\d', name, re.I) or re.match(r'car[-_ ]\d|r-caroline|caroline', ident, re.I)):
        return other
    sixties = not year or year <= 1968
    return 'north' if sixties and re.search('caroline ?north', name, re.I) else 'south' if sixties and re.search('caroline ?south', name, re.I) else 'caroline'


def shelved(ident, name, day, item):
    """The station of a tape whose own name gives none, by its item's title, where that has one ship ("Radio Caroline 1974")."""
    title = item['title']
    if ALL_DUTCH.search(name) or OTHERS.search(title) or OTHERS.search(name) or (re.search('caroline', title, re.I) and re.search('rni|northsea|noordzee', title, re.I)):
        return None
    return station(ident, f'{title} {name}', day)


def dutch(key, name, day, hours):
    """How much of a tape is in Dutch, as its name has it: 2 where it is, 1 where it names DJs of both of its ship's
    services, 0 where it's in English or doesn't say. Northsea's Dutch service had its days from 6 March 1971, and
    Caroline's from her return at Easter 1979 until she sank."""
    name = name.replace('_', ' ')
    if re.search(r'\(dutch\)', name, re.I):
        return 2
    if key == 'northsea':
        ours = NORTHSEA_ENGLISH.search(re.sub('RNI|International', '', name))
        if day and day < datetime.date(1971, 3, 6) or ours and re.search('nieuws', name, re.I):  # an hour in English, the news in Dutch
            return 0
        if NORTHSEA_DUTCH.search(name):
            return 1 if ours else 2
        return 2 if not ours and (re.search(r'top ?50', name, re.I) or hours and 5 * 60 <= hours[0] < 19 * 60) else 0
    others = [dj for dj, p in DJS.items() if dj not in IN_DUTCH and p.search(name)]
    if key == 'caroline' and day and hours and datetime.date(1979, 4, 16) <= day <= datetime.date(1980, 3, 19) and 6 * 60 <= hours[0] < 18 * 60:
        return 1 if set(others) - IN_BOTH else 2
    return 0 if key not in ('caroline', 'atlantis') or not DUTCH.search(name) else 1 if others else 2


def part_of_day(hours):
    """The time of day a tape is from, for one whose name gives no DJ and no show."""
    h = hours[0] // 60 if hours else -1
    return '' if h < 0 else 'Through the night' if h < 5 else 'Early morning' if h < 9 else 'The morning' if h < 12 else 'The afternoon' if h < 18 else 'The evening'


def title(name, hours, day=None):
    """What the page calls a tape: its DJs in the order the name gives them, and its show, or the holiday it's from."""
    n = re.sub(r'([a-z])([A-Z])', r'\1 \2', re.sub(r'\.mp3$', '', name, flags=re.I)).replace('_', ' ').replace('Mc Kenzie', 'McKenzie')
    who = sorted(((m.start(), dj) for dj, p in DJS.items() if (m := p.search(n))))
    who = [dj for _, dj in who][:4]
    show = next((m.expand(s) if '\\' in s else s for p, s in SHOWS if (m := p.search(n))), '')
    if not show and day and day.month == 12 and day.day in (25, 31):
        show = 'Christmas Day' if day.day == 25 else 'New Year’s Eve'
    names = ', '.join(who[:-1]) + (' and ' if len(who) > 1 else '') + who[-1] if who else ''
    if names and show:
        return names + ': ' + show
    metres = re.search(r'(?<!\d)(192|199|244|259|319|389|962)(?:m| ?gh|\)|\b)', n)
    loose = next((t for p, t in LOOSE if p.search(n)), '')
    return names or (show[:1].upper() + show[1:]) or loose or part_of_day(hours) or (f'On {metres.group(1)} meters' if metres and metres.group(1) != '962' else 'On the air')


def described(ident, path, secs, fix, item):
    """What a file of an item is, by its name, what its item's title adds, and what fixes.json has on it (fix): its
    row, or None for one that isn't a ship's. nl: how much of it is in Dutch (dutch)."""
    name, page = path.split('/')[-1], item['title'] if sum(not private for *_, private in item['files']) == 1 else ''  # of one file alone, its item's title says as much as its name
    day, at = dated(name)
    if not day and 'when' not in fix:
        day = dated(page)[0]
    hours = clock(name, at, secs)
    if 'day' in fix:
        day = datetime.date.fromisoformat(fix['day']) if fix['day'] else None
    if 'hours' in fix:
        hours = fix['hours']
    key = fix.get('station') or station(ident, name, day) or shelved(ident, name, day, item)
    if not key:
        return None
    nl = fix.get('dutch', dutch(key, name, day, hours))
    when, more = about(name), about(page)
    made = fix.get('when', when)
    near = day or (datetime.date.fromisoformat(made + '-15') if len(made) == 7 else None)
    if hours and near and 'hours' not in fix and (fix['clock'] == 'Holland' if 'clock' in fix else hollands(key, name, near, nl)):
        day, hours = london(day, made, hours)
    called = title(name, hours, day)
    if (says := title(name, None, day)).startswith('On ') or says in dict(LOOSE).values():  # it names nobody, and no show
        called = next((t for t in [title(page, None, day)] if not t.startswith('On ')), called)
    return {'st': key, 'i': ident, 'f': path, 'd': min(secs, fix.get('to', secs)), 'day': day.isoformat() if day else '', 'when': day.isoformat() if day else fix.get('when', more if more.startswith(when) else when), 'hours': hours,
            'nl': nl, 't': (fix.get('title') or called) + ('', ', partly in Dutch', ', in Dutch')[nl]}


def djs(x):
    """The DJs a tape's own name gives."""
    name = x['f'].split('/')[-1]
    return {dj for dj, p in DJS.items() if p.search(name)}


def tapes(copies=False):
    """Every tape of the ships, once: its station, item, file, length, day, hours and title. Of a tape posted
    twice, the copy whose name says the more: its hours, then its DJs, then its show. copies: with those that only their
    sound shows to be one recording (copies.py), which are otherwise joined (unlike)."""
    fixed, best = fixes('ships'), {}
    for ident, item in whole().items():
        for path, secs, _, private in item['files']:
            name, fix = path.split('/')[-1], fixed.get(f'{ident}/{path}', {})
            if secs < SHORTEST or private or fix.get('out') or not (row := described(ident, path, secs, fix, item)):
                continue
            day, hours = row['day'], row['hours']
            says = (bool(hours), bool(fix), len(djs(row)), len(row['t']))
            once = (round(secs / 3), day, hours and hours[0] // 20) if day else (secs, re.sub(r'^19\d\d 00 00 +', '', name)[:14], None)
            if once not in best or says > best[once][0]:
                best[once] = (says, row)
    timed = {k[:2] for k in best if k[2] is not None}
    rows = [row for k, (_, row) in best.items() if k[2] is not None or k[:2] not in timed]
    return rows if copies else unlike(rows, fixed)


def unlike(rows, fixed):
    """The tapes without those that lie in another of them (copies.json): the longest stays, or of two as long the one whose
    name says the more; but a short one with its hours isn't lost to a long one without. What stays has its day and its hours
    from the most of its copies (settled). twins: the tapes it still shares a stretch with."""
    with open(os.path.join(HERE, 'copies.json'), encoding='utf-8') as f:
        found = json.load(f)
    by, near = {f"{x['i']}/{x['f']}": x for x in rows}, {}
    for a, b, start, minutes, _ in found:
        if a in by and b in by:
            near.setdefault(a, []).append((b, start, minutes * 60))
            near.setdefault(b, []).append((a, -start, minutes * 60))

    def says(key):
        x = by[key]
        return bool(x['hours']), len(x['when']), len(djs(x)), x['d'], key

    stays, whose = {}, {}  # each tape that stays, with those it stands for; and of each of those, which it is
    for y in sorted(near, key=lambda k: (-by[k]['d'], k)):
        secs = by[y]['d']
        host = next((x for x, _, both in near[y] if x in stays and both > WITHIN * secs
                     and (by[x]['hours'] or not by[y]['hours'] or secs > WITHIN * by[x]['d'])), None)
        if host is None:
            stays[y] = []
        elif secs > WITHIN * by[host]['d'] and says(y) > says(host):
            stays[y] = [*stays.pop(host), host]
            whose.update(dict.fromkeys(stays[y], y))
        else:
            stays[host].append(y)
            whose[y] = host
    out = {k: x for k, x in by.items() if k not in whose}
    for k, copies in stays.items():
        same = [(by[y], start, both, fixed.get(y, {})) for y, start, both in near[k] if both > MOSTLY * min(by[k]['d'], by[y]['d'])]
        twins = {whose.get(n, n) for y in (k, *copies) for n, _, _ in near[y]} - {k}
        out[k] = settled(by[k], fixed.get(k, {}), same) | {'twins': sorted(twins)}
    return list(out.values())


def settled(x, fix, copies):
    """A tape with the day and the hours that the most of its copies give, itself one of them; and where its name gives no DJ,
    a copy's title. copies: each a tape, the seconds into this one that it starts, those they share, and its corrections. One
    heard counts for five, one named with its weekday for two, and the hours of a collector who isn't always on Holland's
    clock (DUTCH_CLOCK) for a half."""
    if PIECES.search(x['f']):
        return x
    days, starts = [], []  # each copy's word on when this tape starts: its day, and its minutes from that day's midnight, which can be under 0
    for y, start, _, heard in [(x, 0, 0, fix), *(c for c in copies if not PIECES.search(c[0]['f']))]:
        name, on = y['f'].split('/')[-1], y['hours'][0] - round(start / 60) if y['hours'] else None
        trust = 2 if WEEKDAY.search(name) else 1
        if on is not None:
            starts.append((on % 1440, 5 if 'hours' in heard or 'clock' in heard else 0.5 if y['st'] == 'caroline' and any(p.search(name) for p in DUTCH_CLOCK) else trust))
        if y['day']:
            days.append((datetime.date.fromisoformat(y['day']), on, 5 if 'day' in heard else trust))

    def near(a, b):
        return min(abs(a - b), 1440 - abs(a - b)) <= 12

    x, own = dict(x), x['hours'][0] % 1440 if x['hours'] else None
    if starts:
        on = max(starts, key=lambda a: sum(n for b, n in starts if near(a[0], b)))[0]  # its own, where as many say so
        if own is None or not near(own, on):
            own = max((a for a in starts if near(a[0], on)), key=lambda a: a[1])[0]
            x['hours'] = [own, own + round(x['d'] / 60)]
    if days:
        days = [((day + datetime.timedelta(days=round((on - own) / 1440) if on is not None else 0)).isoformat(), n) for day, on, n in days]
        x['day'] = x['when'] = max(days, key=lambda a: sum(n for b, n in days if a[0] == b))[0]
    elif not x['when']:
        x['when'] = max((y['when'] for y, *_ in copies), key=len, default='')
    named = [y for y, _, both, heard in sorted(copies, key=lambda c: -c[2]) if both > MOSTLY * x['d'] and ('title' in heard or djs(y) and not djs(x))]
    if named and 'title' not in fix:
        x['t'], x['nl'] = named[0]['t'], named[0]['nl']
    return x


def known():
    """Every file of the ships', by 'item/file': what build.py makes of a row, whichever copy it names and however short."""
    fixed = fixes('ships')
    return {f'{ident}/{path}': row for ident, item in whole().items() for path, secs, _, _ in item['files']
            if (row := described(ident, path, secs, fixed.get(f'{ident}/{path}', {}), item))} | {f"{x['i']}/{x['f']}": x for x in tapes()}


def place(key, day):
    """Where a station broadcast from on a day, or in a month or a year; of one that moved, for a tape with no date, its sea."""
    places = STATIONS[key][1]
    return next(where for last, where in places if int(day[:4]) <= last) if day else places[0][1] if len(places) == 1 else 'in the North Sea'


if __name__ == '__main__':
    from collections import Counter
    T = tapes()
    hours = Counter()
    for x in T:
        hours[x['st']] += x['d'] / 3600
    print(len(T), 'tapes,', round(sum(hours.values())), 'hours;', sum(bool(x['day']) for x in T), 'dated,', sum(bool(x['hours']) for x in T), 'with their hours')
    for key, h in hours.most_common():
        print(f'{STATIONS[key][0]:30s}{h:8.1f}')
