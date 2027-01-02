# SPDX-License-Identifier: MPL-2.0
"""The Dutch station's tapes: which pirate each recording is of, when it was made, and who is on it, read from its file's name.

The pirates that broadcast in Dutch: first from ships and an island in the North Sea (Radio Veronica, Radio Mi Amigo, Radio
Monique and others, 1960 to 1989), then from attics and sheds on land, where there are some still. Radio Caroline, Radio
Northsea and Radio Atlantis, which broadcast in English and Dutch, are 558's, whole (the owner's call, 1 January 2027); so
Radio Mi Amigo's few evenings in English are here with the rest of it, and marked.

The collectors who posted the tapes name them by station, day, hours, DJs and show ("Veronica - 1971-12-25 - 1300-1600 - Lex
Harding - Top 40"), the day before the month where they don't start with the year. What the names get wrong, and what they
leave out, is in fixes.json, by item and file. The hours are Amsterdam's, which the station goes by, so none has to be set to
another clock. What isn't a pirate's broadcast is out: licensed stations that took a pirate's name (Veronica after 1974, 192
and 1224 later, Roulette in 1991), reunions and programs about the pirates. Nothing is left out for what is said on it.

Read by plan.py and build.py, from the uploads survey.py read whole (research/library/dutch_whole.json.gz).
"""
import datetime
import gzip
import itertools
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
WHOLE = os.path.join(os.path.dirname(HERE), 'library', 'dutch_whole.json.gz')
SHORTEST = 1200  # seconds: a shorter tape isn't a program
LONGEST = 2.5 * 3600  # the most of a tape without its hours at a time
AROUND = 150  # seconds either side of where two programs of a tape are said to meet that are searched for a pause (hear.py)
EARLY, LATE = 60, 30  # and the most a program may begin before its hour by the tape's clock, and after, where no time signal says when that was
PIP, SIGNAL = (0.7, 0.97), 7  # how long the pause between two pips of a time signal is, in seconds, and how long the signal

ROSS, LAISSEZ = 'aboard the Ross Revenge', 'aboard the Laissez Faire'
# Each station: its name, and where it broadcast from by the years it did (the last year of each). The announcer has a line for
# each (tools/voices/scripts.txt, from).
STATIONS = {
    # at sea
    'veronica': ('Radio Veronica', [(1964, 'aboard the Borkum Riff'), (9999, 'aboard the Norderney')]),
    'amigo': ('Radio Mi Amigo', [(1978, 'aboard the Mi Amigo'), (9999, 'aboard the Magdalena')]),
    'monique': ('Radio Monique', [(9999, ROSS)]),
    '558': ('Radio 558', [(9999, ROSS)]),
    '819': ('Radio 819', [(9999, ROSS)]),
    'delmare': ('Radio Delmare', [(1978, 'aboard the Aegir'), (9999, 'aboard the Aegir II')]),
    'dolfijn': ('Radio Dolfijn', [(9999, LAISSEZ)]),
    '227': ('Radio 227', [(9999, LAISSEZ)]),
    'noordzee': ('Radio Noordzee', [(9999, 'from the REM island')]),
    'antwerpen': ('Radio Antwerpen', [(9999, 'aboard the Uilenspiegel')]),
    # on land, by town
    'capitol': ('Radio Capitol', [(9999, 'Hilversum')]),
    'reno': ('Radio Reno', [(9999, 'Hilversum')]),
    'benelux': ('Radio Benelux', [(9999, 'Hilversum')]),
    'freemusic': ('Free Music Radio', [(9999, 'Hilversum')]),
    'international': ('Radio International', [(9999, 'Hilversum')]),
    'caribe': ('Caribe Radio', [(9999, 'Hilversum')]),
    'vrb': ('VRB Radio', [(9999, 'Hilversum')]),
    '538': ('Radio 538', [(9999, 'Hilversum')]),
    'randstad': ('Radio Randstad', [(9999, 'Hilversum')]),
    'blacknoise': ('Blacknoise Radio', [(9999, 'Hilversum')]),
    'city': ('Cityradio', [(9999, 'Hilversum')]),
    'escona': ('Radio Escona', [(9999, 'Hilversum')]),
    'centauri': ('Alpha Centauri', [(9999, 'Hilversum')]),
    'raff': ('Raff 102', [(9999, 'Hilversum')]),
    'jam': ('Jamradio', [(9999, 'Hilversum')]),
    'starpoint': ('Starpoint Dance FM', [(9999, 'Hilversum')]),
    'roulette': ('Roulette 103', [(9999, 'Baarn')]),
    'digitaal': ('Digitaal Hit FM', [(9999, 'Baarn')]),
    'duikelaar': ('Radio Duikelaar', [(9999, 'Baarn')]),
    'zilvermeeuw': ('Radio Zilvermeeuw', [(9999, 'Baarn')]),
    'vrijbaarn': ('Radio Vrij Baarn', [(9999, 'Baarn')]),
    'commodore': ('Radio Commodore', [(9999, 'Baarn')]),
    'soest': ('Vrije Radio Soest', [(9999, 'Soest')]),
    'keistad': ('Keistad FM', [(9999, 'Amersfoort')]),
    'super': ('Superradio', [(9999, 'Amersfoort')]),
    'mercurius': ('Radio Mercurius', [(9999, 'Amsterdam')]),
    'decibel': ('Radio Decibel', [(9999, 'Amsterdam')]),
    'nova': ('Radio Nova', [(9999, 'Amsterdam')]),
    'unique': ('Radio Unique', [(9999, 'Amsterdam')]),
    'counterpoint': ('Counterpoint', [(9999, 'Amsterdam')]),
    'hifreak': ('HiFreak FM', [(9999, 'Amsterdam')]),
    'laser': ('Laser FM', [(9999, 'Amsterdam')]),
    'hofstad': ('Hofstad Radio', [(9999, 'The Hague')]),
    'stad': ('Radio Stad', [(9999, 'The Hague')]),
    'exclusief': ('Radio Exclusief', [(9999, 'The Hague')]),
    'rotterdam': ('Radio Atlantis', [(9999, 'Rotterdam')]),
    'goes': ('Radio Unique', [(9999, 'Goes')]),
    'delta': ('Delta Radio', [(9999, 'Nijmegen')]),
    'hengst': ('Radio Witte Hengst', [(9999, 'Epe')]),
    'gemini': ('Radio Gemini', [(9999, 'Belgium')]),
    'maeva': ('Radio Maeva', [(9999, 'Belgium')]),
    'muziekfabriek': ('Radio Muziekfabriek', [(9999, 'the Netherlands')]),
    'bandkraker': ('The Bandkraker', [(9999, 'the Netherlands')]),
    'bluffer': ('Billy de Bluffer', [(9999, 'the Netherlands')]),
    'montecarlo': ('Montecarlo Radio', [(9999, 'Twente')]),
}
SEA = ('veronica', 'amigo', 'monique', '558', '819', 'delmare', 'dolfijn', '227', 'noordzee', 'antwerpen')
# What isn't for this station, by a file's name or its upload's: licensed stations, reunions, programs about the pirates, the
# ships' English stations, which are 558's, and a collector's odds and ends
OTHERS = re.compile(r'legale periode|13-12-1992|reunion|50 jaar|\btros\b|caroline(?! 5-24)|\brni [12]\d\d  ?\d|luxemburg|\bbar\b|rni jingles|radio atlantis laatste|historie mi amigo|geschiedenis|tour of|explosion|adrift|boarding by|'
                    r'countdown of sound|dx archive|remembering rni|simon barr?[ae]tt(?!.*frans)|dance radio|zender meteor|crazytime|opname oo|op de kabel|\brno\b|sonopresse', re.I)
TELL = [  # how a file's station is told, by its upload, its name or both, the first that fits: (station, uploads, names)
    ('558', r'^558-1988|^558-819', r''), ('819', r'^(?:71-two|819-|caroline-1989)', r'\b819\b'),
    ('noordzee', r'^noordzee-rem', r''), ('delmare', r'^(?:del-?mare|car-84-b|car-25-b)', r''), ('dolfijn', r'^(?:dolfijn-1966|72-dolfjin)', r''), ('227', r'^(?:227-|70-three)', r''),
    ('antwerpen', r'^antwerpen', r''), ('monique', r'^monique', r''), ('amigo', r'', r'mi[ _]?-?amigo'), ('veronica', r'', r'veronica|(?<![a-z])voo(?![a-z])'),
    ('reno', r'', r'radio reno'), ('freemusic', r'', r'free music radio'), ('benelux', r'^benelux', r''), ('capitol', r'', r'capitol'), ('vrb', r'^vrb', r''), ('randstad', r'', r'^randstad'), ('538', r'^radio-538', r'radio 538'),
    ('city', r'^cityradio', r''), ('escona', r'', r'escona'), ('blacknoise', r'', r'blacknoise'), ('jam', r'', r'^jamradio'), ('caribe', r'', r'radio caribe'), ('international', r'', r'radio international'), ('centauri', r'', r'alpha centauri'),
    ('raff', r'^raff', r''), ('starpoint', r'^starpoint', r''), ('roulette', r'^roulette', r''), ('digitaal', r'^digitaal', r''), ('duikelaar', r'', r'duikelaar'), ('zilvermeeuw', r'', r'zilvermeeuw'), ('vrijbaarn', r'', r'radio vrij baarn'),
    ('commodore', r'', r'commodore baarn'), ('soest', r'', r'vrije radio soest'), ('keistad', r'^keistad', r''), ('super', r'^superradio', r''), ('mercurius', r'^mercurius', r''), ('decibel', r'^decibel', r''), ('nova', r'^radio-nova', r''),
    ('unique', r'^unique_', r''), ('goes', r'^unique-goes', r''), ('counterpoint', r'^counterpoint', r''), ('hifreak', r'^hifreak', r''), ('laser', r'^laser-fm', r''), ('hofstad', r'^hofstad-1981', r''), ('stad', r'^radio-stad-den-haag', r''),
    ('exclusief', r'^radio-exclusief', r''), ('rotterdam', r'^atlantis-rotterdam', r''), ('delta', r'^delta-', r''), ('hengst', r'^witte-hengst', r''), ('gemini', r'^gemini', r''), ('maeva', r'^maeva', r''),
    ('muziekfabriek', r'muziekfabriek', r''), ('bandkraker', r'bandkraker', r''), ('bluffer', r'^dutchpolka', r'bluffer'), ('montecarlo', r'^dutchmediumwave', r''),
]
TELL = [(key, re.compile(item, re.I), re.compile(name, re.I)) for key, item, name in TELL]

# Who is on them, as their names are spelled, and how the collectors spell them
VAN = r'v(?:an)?\.? ?(?:d\.?|de|der|den)? ?'
DJS = {
    # Veronica's
    'Cees van Zijtveld': r'zijtveld', 'Tineke': r'tineke', 'Stan Haag': r'(?:stan|\bs) ?haag|michelle-(stan)-herman', 'Brenda': r'brenda', 'Will Luikinga': r'luc?k?i?kinga', 'Tom Collins': r'tom ?collins', 'Hans Mondt': r'(?:hans|\bh) ?mondt',
    'Lex Harding': r'lex ?hardinge?', 'Bart van Leeuwen': r'b(?:art)? ?v(?:an)? ?leeuwen', 'Frans Nienhuys': r'nie?n?hui?y?i?s', 'Gaston Huysman': r'huysman', 'Joost den Draaijer': r'den ?dra+i?j?er', 'Gerard de Vries': r'gerard ?de ?vries',
    'Trees Gerards': r'trees ?gerards', 'Jos Smulders': r'jos ?smulders', 'Rob Out': r'rob ?out(?! ?show)|\(rob out\)', 'Chiel Montagne': r'montagne', 'Eddy Becker': r'eddy ?becker', 'Klaas Vaak': r'klaas ?vaak', 'Johnny Dark': r'johnny ?dark',
    'Berry Zand Scholten': r'zand ?scholten', 'Kees Helleman': r'helleman', 'Ted Bouwens': r'bouwens', 'Bull Verweij': r'verweij', 'Wim van der Veen': r'wim ?van ?der ?veen', 'Pierre Kartner': r'kartner', 'Hans Barendse': r'barendse',
    'Frans van der Beek': r'frans ?' + VAN + r'beek', 'Sieb Kroeske': r'kroeske', 'Arend Langenberg': r'langen?berg', 'Ria Valk': r'ria ?valk', 'Anouska': r'anouska', 'Leo de Later': r'leo ?de ?later', 'Kees Man in ’t Veld': r'k(?:ees)? ?man ?in ?\W?t? ?veld',
    'Karel van de Kemp': r'karel ?' + VAN + r'kemp', 'Robbie Dale': r'robbie ?dale', 'Ferry Maat': r'ferry ?maat',
    # Mi Amigo's
    'Peter van Dam': r'peter ?v(?:an)? ?dam', 'Norbert': r'norbert', 'Frans van der Drift': r'frans ?' + VAN + r'drift', 'Joop Verhoof': r'joop ?verhoof', 'Mike Moorkens': r'moorken', 'Graham Gill': r'graham ?gill', 'Marc Jacobs': r'mar[ck] ?jacobs',
    'Herman de Graaf': r'herman ?(?:de|vd)? ?graaf|stan-(herman)-ferry', 'Ton Schipper': r'ton ?schipper', 'Ferry Eden': r'ferry ?eden|herman-(ferry)-roger', 'Michelle': r'michelle', 'Frank van der Mast': r'frank ?' + VAN + r'mast', 'Ad Petersen': r'ad ?petersen',
    'Bert Bennett': r'bert ?bennett?', 'Dominee Toornvliet': r'toornvliet', 'Jan van der Meer': r'jan ?' + VAN + r'meer', 'Patrick Valain': r'valain', 'Hugo Meulenhof': r'meulenhof', 'Stuart Russell': r'stuart ?russell?', 'Haike Dubois': r'haike(?! ?- ?svb)',
    'Roger Mathews': r'roger ?matt?hews|ferry-(roger)$', 'Johan Visser': r'johan ?visser', 'Nico van der Stee': r'nico ?' + VAN + r'stee', 'Wim de Groot': r'wim ?de ?groot', 'Daniël Bolen': r'daniel ?boo?len', 'Johan Vermeer': r'johan ?vermeer',
    'Ben van Praag': r'ben ?van ?praag', 'Patrick Dubateau': r'dubateau', 'Steven Bishop': r'ste(?:v|ph)en ?bishop', 'Rob Hudson': r'rob ?hudson', 'Norman Barrington': r'norman[ _]?barrington', 'Brian Anderson': r'brian ?anderson', 'Graham Kaye': r'gra(?:ham|eme) ?kaye?',
    'Mike Hagler': r'mike ?hagler', 'Tony Allan': r'tony ?allan', 'Brian McKenzie': r'brian ?mc ?kenzie',
    # Monique's, 558's and 819's
    'Ad Roberts': r'ad ?roberts', 'Frits Koning': r'frits ?(?:de ?)?koning', 'Maarten de Jong': r'maarten ?de ?jong', 'Rob Harthold': r'harthold', 'Walter Simons': r'walter ?simons', 'Jan Veldkamp': r'veldkamp', 'Elly van Amstel': r'elly ?van ?amstel',
    'Herbert Visser': r'herbert ?visser', 'Dick Verheul': r'verheul', 'Peter de Groot': r'peter ?de ?groot', 'Ronald van der Meiden': r'ronald ?' + VAN + r'meiden', 'Sebastiaan Black': r'sebastiaan ?black', 'Tony Berk': r'tony ?berk',
    'Erwin van der Bliek': r'erwin ?' + VAN + r'bliek', 'Wim van Egmond': r'wim ?van ?egmond', 'Ron van der Plas': r'ron ?' + VAN + r'plas', 'Bart Steenman': r'steenman', 'Fred van Amstel': r'fred ?van ?amstel', 'Pete McKenzie': r'pete ?mc ?kenzie',
    'Raymond Balsink': r'balsink', 'Krijn Torringa': r'torringa', 'Colin Peters': r'colin ?peters', 'Edo Peters': r'edo ?peters', 'Rick van Houten': r'rick ?van ?houten', 'Mirjam Verhoef': r'mirjam ?verhoef',
    # the other ships', and the island's
    'Look Boden': r'look ?bode[nm]', 'Dick Weeda': r'weeda', 'Lodewijk den Hengst': r'lodewijk ?de ?hengst', 'John van Doorn': r'john ?van ?doorn', 'Peter van der Hoven': r'peter ?' + VAN + r'hoven', 'John Anderson': r'john ?anderson', 'Kees Mulder': r'kees ?mulder',
    'Gerard van der Zee': r'gerard ?' + VAN + r'zee', 'Johan Rood': r'johan ?rood', 'Ben Bruna': r'bruna',
    # Hilversum's
    'Gerard van Velsen': r'van ?velsen', 'Ruud Verhoof': r'ruud ?verhoof', 'Lex Vermeer': r'lex ?vermeer', 'Otto Kleine': r'otto ?kleine', 'Albert': r'gast dj albert', 'Arno van der Laan': r'arno ?van ?der ?laan', 'Frans Brinkman': r'brinkman', 'Rob Holland': r'rob ?holland',
    'Ton Outlaw': r'outlaw', 'Wilma van ’t Hooft': r'wilma ?van', 'Ronald Nuus': r'nuus', 'Leo Terschegget': r'terschegget', 'Herman Kuipers': r'kuipers', 'Carel Andrews': r'carel ?andrews', 'Raymond de Zwart': r'raymond ?de ?zwart', 'Felix de Haas': r'felix ?de ?haas',
    'Peter de Klein': r'peter ?de ?klein', 'Sam Boogie': r'sam ?boogie', 'Ferry de Groot': r'ferry ?de ?groot', 'Michael Carter': r'michael ?carter', 'Frank ter Brugge': r'ter ?brugge', 'Kees Poppes': r'poppes', 'Nicole van der Stadt': r'nicole ?van', 'Coco': r'\bcoco\b',
    'Paulien': r'paulien', 'Rob van den Berg': r'rob ?vd ?berg', 'Hans de Ruiter': r'hans ?de ?ruiter', 'René van Dijk': r'ren[eé]e? ?van ?dijk', 'Carl Morton': r'carl ?morton', 'Rogier de Groot': r'rogier ?de ?groot', 'Ferry van der Lee': r'ferry ?vd ?lee', 'Frans Figaro': r'figaro',
    'Patrick van der Leelie': r'jamradio \(patrick', 'Berry Visser': r'berry ?visser', 'Dennis Versteeg': r'versteeg', 'Mark Peeters': r'mark ?peeters', 'John Akkerman': r'akkerman', 'Peter de Winter': r'peter ?de ?winter', 'Dennis van Geffen': r'van ?geffen',
    # Baarn's and Amersfoort's
    'Chris van der Heide': r'chris ?van ?der ?heide', 'Danny van der Heide': r'danny ?vd ?heide', 'Ed van Dijk': r'\bed ?van ?dijk', 'Erwin de Heus': r'de ?heus', 'Roy van der Ven': r'roy ?vd ?ven', 'Frank van Leeuwen': r'frank ?van ?leeuwen', 'Jeroen van Straten': r'van ?straten',
    'Frank van den Berg': r'frank ?v(?:an|d) ?(?:de)? ?berg', 'Fred Veerman': r'veerman', 'Geert de Groot': r'geert ?de ?groot', 'Harry de Wilde': r'de ?wilde', 'Harry van ’t Hof': r'harry ?van', 'Henk Roos': r'henk ?roos', 'Henry Luchtmeijer': r'luchtmeijer',
    'Jaap van Leeuwen': r'jaap ?van ?leeuwen', 'Edwin Hoekstra': r'hoekstra', 'Jacky Horst': r'jacky ?horst', 'Sandra Sital': r'sital', 'Jeroen van Son': r'jeroen ?van ?[sz]on', 'John van der Stadt': r'john ?vd ?stadt', 'Lion Keezer': r'lion ?kee[sz]er',
    'Niels Mulder': r'niels ?mulder', 'Peter Hofstra': r'hofstra', 'Peter van Diermen': r'van ?dier?men', 'Peter van Mourik': r'van ?m[ao]u?rik', 'Sebastiaan Stevens': r'sebastiaan ?stevens', 'Petra de Wit': r'petra ?de ?wit', 'Cary Nael': r'nael',
    'Rob St. John': r'rob ?st ?john', 'Sandra Verhoef': r'sandra ?verhoef', 'Thorvald de Geus': r'thorvald', 'Wilco de Ruiter': r'wilco', 'Mark Bodegraven': r'bodegraven',
    # Amsterdam's and the others'
    'Ron van Dijk': r'ron ?van ?dijk', 'Jeroen van de Brink': r'jeroen ?van ?de ?brink', 'Ferry Veenstra': r'veenstra', 'Daniel Zondervan': r'zondervan', 'Olaf van Thoolen': r'thoolen', 'John Hendriks': r'hendriks', 'Dennis Ruyer': r'ruyer', 'Frans van Dijk': r'frans ?van ?dijk',
    'Berry de Bruin': r'berry ?de ?bruin', 'John Visser': r'john ?visser', 'Dave Minneboo': r'minneboo', 'Ken Nichols': r'ken ?nichols', 'Edward Dekker': r'edward ?dekker', 'Marc Sanders': r'mar[ck]? ?sanders', 'Ed de Lange': r'ed ?de ?lange',
    'Jeroen van Inkel': r'van ?inkel', 'Rob van Someren': r'van ?someren', 'René de Leeuw': r'rene ?de ?leeuw', 'Johan Starreveld': r'starreveld', 'Sonny Crockett': r'crockett', 'Deks Dekster': r'dekster', 'Peter Vos': r'peter ?vos', 'Robert Tillman': r'tillman',
    'Ruud van Velzen': r'ruud ?van ?velzen', 'Rob van der Meer': r'rob ?vd ?meer', 'Rob Ronder': r'ronder', 'Marc Hermans': r'marc ?hermans', 'Maurice': r'\bmaurice\b',
}
DJS = {who: re.compile(p, re.I) for who, p in DJS.items()}
# What a tape is of, where its name says: its programs' names, in Dutch as they were, and what was special about it
SHOWS = [
    (r'\bogm\b|ook ?goe(?:de|ie) ?morgen|ogm(?=\.|$|-)', 'Ook Goeiemorgen'), (r'\bmtuw\b|muziek ?terwijl ?u ?werkt', 'Muziek Terwijl U Werkt'), (r'koffietijd', 'Koffietijd'), (r'haag ?v ?andaag|haag vandaag', 'Stan Haag Vandaag'),
    (r'wil ?wil ?wel', 'Wil Wil Wel'), (r'lexjo', 'Lexjo'), (r'\babtt\b', 'ABTT'), (r'top[ -]?1000', 'the Top 1000'), (r'jukebox', 'Jukebox'),
    (r'belgische top ?15', 'the Belgian Top 15'), (r'belgische disco top', 'the Belgian disco chart'), (r'joepie top ?50', 'the Joepie Top 50'), (r'bil?l?board hot ?100', 'the Billboard Hot 100'), (r'american ?top ?100', 'the American Top 100'), (r'texas (?:usa )?top ?40', 'the Texas Top 40'),
    (r'flitsende ?50', 'the Haagse Flitsende 50'), (r'classic top ?80', 'the Classic Top 80'), (r'gooise hitparade', 'the Gooise Hitparade'), (r'roulerende ?36', 'De Roulerende 36'), (r'persoonlijke top ?10|personal top ?20', 'a listener’s own top ten'), (r'smoking ?top ?3', 'the Smoking Top 3'),
    (r'geen top 40', 'a gale, and no Top 40'), (r'eerste maal top ?40', 'the first Top 40'), (r'top ?100(?!0)', 'the Top 100'), (r'top ?50', 'the Top 50'), (r'top ?40|\bt40\b', 'the Top 40'), (r'tipparade', 'the Tipparade'),
    (r'nashville', 'Nashville Tennessee'), (r'schoon ?schip', 'Schoonschip'), (r'teenager toppers', 'Teenager Toppers'), (r'muziek expres', 'Teenager Muziek Expres'), (r'zwarte schijf', 'De Zwarte Schijf'), (r'middag magazine', 'Zondagmiddagmagazine'), (r'uit de koers', 'Uit de Koers'),
    (r'men ?vraagt', 'Men Vraagt, Wij Draaien'), (r'gou[dt] ?van ?out', 'Goud van Out'), (r'rob ?out ?show', 'the Rob Out Show'), (r'blijft als u', 'Veronica Blijft Als U Dat Wilt'), (r'gouwe ?ouwe', 'Gouwe Ouwe'), (r'rally ?sport', 'Rallysport'), (r'telesport', 'Telesport'),
    (r'hitbewust', 'the first Hitbewust'), (r'fietsen ?rond', 'Fietsen Rond de Tafel'), (r'vader ?abraham', 'the Vader Abraham Show'), (r'rock and roll revival', 'the Rock and Roll Revival Show'), (r'moet aan land', 'Veronica Moet aan Land'), (r'welkom ?op ?538', 'welcome to 538 meters'),
    (r'rolling stones dag', 'a day of the Rolling Stones'), (r'hollies', 'The Hollies'), (r'windkracht ?12', 'a hurricane at sea'), (r'laatste ?half ?uur ?op ?192', 'the last half hour on 192 meters'), (r'omzetten', 'over to 538 meters'),
    (r'baken ?16.*eerste aflevering|eerste aflevering.*baken', 'the first Baken 16'), (r'baken ?16', 'Baken 16'), (r'koffie ?met ?(?:of|haike)|\bkmoz\b', 'Koffie Met of Zonder'), (r'scheeps ?beschuit', 'Koffie met Scheepsbeschuit'), (r'tot elven', 'Tot Elven op de Koffie'), (r'koffie ?op ?zondag', 'Koffie op Zondag'),
    (r'schijven ?voor|\bsvb\b', 'Schijven voor Bedrijven'), (r'keukenpret', 'Keukenpret'), (r'tussen baken|\btbes\b', 'Tussen Baken en Schipper'), (r'stuurboord', 'Stuurboord'), (r'flash ?back ?show', 'the Flashback Show'), (r'vlaams op', 'Vlaams op Z’n Best'),
    (r'muziek zonder', 'Muziek Zonder Grenzen'), (r'wakkeren', 'Welkom in de Wereld der Wakkeren'), (r'hof van eden', 'Hof van Eden'), (r'latijn', 'Visserslatijn'), (r'goeienavond', 'Goeienavond'), (r'alles nieuw', 'Alles Nieuw'), (r'cabaret', 'cabaret'), (r'muziekdoos', 'Muziekdoos'),
    (r'op drift \(', 'Op Drift'), (r'terug na drift', 'back after drifting'), (r'lunch ?op ?zee', 'Lunch op Zee'), (r'middag ?pauze', 'Middagpauze'), (r'all round', 'All-Round Hits'), (r'soul party', 'Soul Party'), (r'bowie', 'David Bowie'), (r'10 ?cc', '10cc'), (r'vaarwel 192', 'farewell to 192 meters'),
    (r'terug na 10', 'back after ten days off the air'), (r'incl raid', 'the raid'), (r'schools ?out', 'School’s Out'), (r'return after', 'back after a breakdown'), (r'1 jaar mi amigo', 'one year of Radio Mi Amigo'), (r'gaat het beter', 'Met Peter Gaat Het Beter'), (r'k-tell', 'power hits'),
    (r'zondag ?middag ?matinee|\bzmm\b', 'Zondagmiddagmatinee'), (r'windkracht ?4', 'Windkracht 4 tot 6'), (r'3 ?om ?3', '3 om 3'), (r'opstaan met', 'Opstaan met Monique'), (r'pop ?10', 'Pop 10 Magazine'), (r'meiden ?werk', 'Meidenwerk'), (r'lunchtijd', 'Lunchtijd'), (r'boos ?over', 'cross at not being relieved'),
    (r'broodje ?ross', 'Broodje Ross'), (r'artiesten ?kwis', 'Artiestenkwis'), (r'music ?express', 'Music Express'), (r'ochtend ?stond', 'De Ochtendstond Heeft Muziek in de Mond'), (r'nieuwjaar', 'New Year’s Eve'), (r'change to', 'Radio 558 becomes Radio 819'),
    (r'country style', 'Country Style'), (r'beatles show', 'the first Beatles show'), (r'openings party', 'the opening party'), (r'hitparade', 'the Hitparade'), (r'nigh?t? beat', 'the Night Beat Show'), (r'persconferencie', 'the press conference'),
    (r'muziek bij de koffie', 'Muziek bij de Koffie'), (r'verzoek', 'requests'), (r'tiener ?parade', 'Tienerparade'), (r'muziekparade', 'Muziekparade'),
    (r'zwijmel', 'the Zwijmelshow'), (r'bergafwaarts', 'Bergafwaarts'), (r'producties op', 'Producties op Zondagmiddag'), (r'met jou aan tafel', 'Met Jou aan Tafel'), (r'nacht van baarn', 'De Nacht van Baarn'), (r'luchtbel', 'Luchtbel'), (r'spitsuur', 'Spitsuur'), (r'nachtgeluk', 'Nachtgeluk'),
    (r'het complex', 'Het Complex'), (r'contactlijn', 'the last Contactlijn'), (r'trefpunt', 'the hundredth Trefpunt'), (r'vluchtstrook', 'Vluchtstrook'), (r'vers van de pers', 'the Vers van de Pers Show'), (r'discobeurs', 'from the disco fair'), (r'radio ?files', 'The Radio Files'),
    (r'down town', 'the Downtown Dance Show'), (r'ferry.s collection', 'Ferry’s Collection'), (r'dance classics', 'Dance Classics'), (r'trance experience', 'The Trance Experience'), (r'gapen en slapen', 'Tussen Gapen en Slapen'), (r'tel met decibel', 'Tel met Decibel'), (r'haagse bluf', 'Haagse Bluf'),
    (r'muziek ?bus', 'Muziekbus'), (r'avond mozaïek|avond mozaiek', 'Avondmozaïek'), (r'el toro', 'live at El Toro'), (r'inbeslagname', 'waiting for a raid'),
    (r'laatste ?(?:uur|kwartier)', 'the last hour'), (r'laatste uitzending|einde 1989', 'the last broadcast'), (r'afscheid(?! ad)', 'the farewell'), (r'eerste uitzending', 'the first broadcast'), (r'eerste uur|opening', 'the opening'), (r'eerste op 819', 'the first on 819'),
    (r'\btest|try ?out', 'a test transmission'), (r'non ?-?stop', 'nonstop music'), (r'jingle|reclame|commercial|vormgeving', 'jingles and commercials'),
]
SHOWS = [(re.compile(p, re.I), n) for p, n in SHOWS]
NEVER = re.compile(r'nooit uitgezonden', re.I)  # made for the days after Radio Mi Amigo's transmitter had stopped
ENGLISH = re.compile(r'internationaal|int\'l|in english|^(?!.*(?:peter ?van ?dam|moorkens|herman|dubois|schipper|jacobs)).*(?:norman[ _]barrington|brian ?anderson|graeme ?kay|graham ?kay|mike ?hagler|tony ?allan|stuart ?russell)', re.I)


def whole():
    """Every upload survey.py read, by its identifier."""
    with gzip.open(WHOLE, 'rt', encoding='utf-8') as f:
        return json.load(f)['items']


def fixes():
    """The corrections made by hand: 'item/file' to what is wrong with it."""
    with open(os.path.join(HERE, 'fixes.json'), encoding='utf-8') as f:
        return json.load(f)['tapes']


def dead():
    """The stretches of a tape with nobody on it: {'item/file': [[from, to], ...]}, in seconds. quiet.py finds those with next to
    nothing on them, by the Archive's pictures; fixes.json has the others, a channel's loud hiss or a far station's whistle."""
    with open(os.path.join(HERE, 'quiet.json'), encoding='utf-8') as f:
        return json.load(f) | {k: x['dead'] for k, x in fixes().items() if 'dead' in x}


def _day(y, m, d):
    try:
        x = datetime.date(y + (0 if y > 99 else 1900 if y >= 60 else 2000), m, d)
    except ValueError:
        return None
    return x if datetime.date(1960, 4, 17) <= x <= datetime.date(2026, 12, 31) else None  # Veronica's first day at sea, and the last of the survey


DATES = [(re.compile(p), order) for p, order in (
    (r'(?<!\d)(\d\d?)[-_. ]+(\d\d?)[-_. ]+((?:19|20)\d\d)(?!\d)', 'dmy'), (r'(?<!\d)((?:19|20)\d\d)[-_. ](\d\d)[-_. ](\d\d)(?!\d)', 'ymd'), (r'(?<!\d)((?:19|20)\d\d)[-_ ]?(\d\d)(\d\d)(?!\d)', 'ymd'),
    (r'(?<!\d)(\d\d?)[-.](\d\d?)[-.](\d\d)(?!\d)', 'dmy'), (r'(?<!\d)([0-3]\d)([01]\d)((?:19|20)\d\d|\d\d)(?!\d)', 'dmy'))]


def dated(name):
    """The day a name gives, the first in it, and where in the name it ends."""
    found = []
    for pattern, order in DATES:
        for m in pattern.finditer(name):
            y, mo, d = (int(m.group(order.index(k) + 1)) for k in 'ymd')
            day = _day(y, mo, d)
            if day:
                found.append((m.start(), m.start() - m.end(), m.end(), day))
    return (min(found)[3], min(found)[2]) if found else (None, 0)


MONTHS = [re.compile(p) for p in (r'(?<!\d)(?P<y>19[6-9]\d|20[0-2]\d)[-_. ](?P<m>0[1-9]|1[0-2])[-_. ](?:00|XX|xx)(?!\d)', r'(?<!\d)(?:00|xx|XX)[-_. ]?(?P<m>0[1-9]|1[0-2]) ?[-_. ]?(?P<y>19[6-9]\d|20[0-2]\d)(?!\d)')]


def about(name):
    """The month or the year of a tape whose name doesn't give its day: YYYY-MM or YYYY, or '' where it gives neither, or
    more than one year."""
    m = next((m for p in MONTHS if (m := p.search(name))), None)
    if m:
        return f"{m['y']}-{m['m']}"
    years = set(re.findall(r'(?<!\d)(19[6-9]\d|20[0-2]\d)(?!\d)', name))
    return years.pop() if len(years) == 1 else ''


HOURS = re.compile(r'(?<!\d)([0-2]?\d)[:.]?([0-5]\d)\s?(?:-|to|_|tot)\s?([0-2]?\d)[:.]?([0-5]\d)(?!\d)')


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


def spelled(name):
    """A file's name as it's read: without its ending, and with the words apart that some collectors run together."""
    return re.sub(r'(?<=[a-zë])(?=[A-Z])', ' ', re.sub(r'(?i)\.mp3$', '', name)).replace('_', ' ')


def station(ident, name):
    """The station a file is of (a key of STATIONS), or None: another's, or what isn't a pirate's."""
    if OTHERS.search(name) or re.match(r'(?:radio-veronica-50|radio-veronica-15-july|mi-amigo-de-commercials|professional-volume)', ident):
        return None
    return next((key for key, item, own in TELL if (item.pattern or own.pattern) and item.search(ident) and own.search(name)), None)


def djs(name):
    """Who is on a tape, by its file's name, in the order it has them."""
    n = spelled(name)
    found = sorted((m.start(), who) for who, p in DJS.items() if (m := p.search(n)))
    return [who for _, who in found]


def title(name, hours):
    """What the page calls a tape: who is on it, and its show or shows."""
    n, who, shows = spelled(name), djs(name), []
    for p, what in SHOWS:
        if p.search(n) and what not in shows:
            shows.append(what)
    shows = [s for s in shows if not any(s is not o and s.removeprefix('the ') in o for o in shows)]  # not "the Top 40" beside "the first Top 40"
    shows = [s for s in shows if s not in ('nonstop music', 'a test transmission', 'jingles and commercials')] or shows[:1]
    names = ', '.join(who[:4]) if len(who) > 4 else ', '.join(who[:-1]) + (' and ' if len(who) > 1 else '') + who[-1] if who else ''
    names += ' and others' if len(who) > 4 else ''
    show = ' and '.join(shows[:2])
    if len(who) == 1 and show.startswith(who[0]):  # "Stan Haag Vandaag" is his already
        return show
    return f'{names}: {show}' if names and show else names or show[:1].upper() + show[1:] or part_of_day(hours)


def part_of_day(hours):
    """The time of day a tape is from, for one whose name gives no DJ and no show."""
    h = hours[0] // 60 % 24 if hours else -1
    return 'On the air' if h < 0 else 'Through the night' if h < 5 else 'Early morning' if h < 9 else 'The morning' if h < 12 else 'The afternoon' if h < 18 else 'The evening'


def minutes(span):
    """'13:00-16:03' in minutes after midnight, the end past 24:00 where the tape goes on into the next day."""
    a, b = (int(h) * 60 + int(m) for h, m in (t.split(':') for t in span.split('-')))
    return [a, b if b > a else b + 1440]


def described(ident, path, secs, fix):
    """What a file is, by its name and what fixes.json has on it (fix): its row, or None for one that isn't this station's.
    a and d: the second it starts at in the file, and how long it is. dow: the day of the week, where that's known; part: the part of
    the day, where its voices say good evening and the like, but no hour."""
    name = path.split('/')[-1]
    key = fix.get('station') or station(ident, name)
    if not key:
        return None
    day, at = dated(name)
    if 'day' in fix:
        day = datetime.date.fromisoformat(fix['day']) if fix['day'] else None
    a, b = fix.get('from', 0), min(secs, fix.get('to', secs))
    hours = (minutes(fix['hours']) if fix['hours'] else None) if 'hours' in fix else clock(name, at, secs)
    english = fix.get('english', key == 'amigo' and bool(ENGLISH.search(name)))
    called = fix.get('title') or title(name, hours) + (', never broadcast' if NEVER.search(spelled(name)) else '')
    when = day.isoformat() if day else fix.get('when', about(name))
    return {'st': key, 'i': ident, 'f': path, 'a': a, 'd': b - a, 'day': day.isoformat() if day else '', 'when': when, 'hours': hours, 'en': bool(english),
            'hold': fix.get('hold', ''), 'festive': fix.get('festive', False), 'dow': fix.get('weekday', day.weekday() if day else None), 'part': fix.get('part', ''), 't': called + (', in English' if english and 'English' not in called else '')}


def divided(row, programs):
    """A tape of many hours as its programs, each from the hour it began ([["08:00", "Tom Collins: Ook Goeiemorgen"], ...]) to
    the next one's. A third value is the second it's cut at, for every()."""
    starts = [(minutes(f'{h}-{h}')[0], t) for h, t, *_ in programs]
    seconds = [row['a'] + (m - row['hours'][0]) * 60 for m, _ in starts] + [row['a'] + row['d']]
    return [{**row, 'a': a, 'd': b - a, 'hours': [m, m + round((b - a) / 60)], 't': t, 'en': t.endswith('in English')} for (m, t), a, b in zip(starts, seconds, seconds[1:], strict=False)]


def met(stretches, at, hours):
    """Where a program is cut from the one before it, given the second at which they meet by its tape's clock. That's off by up to
    two minutes, as tapes were changed: so it's where the hour's time signal begins, whose pips come a second apart, or else at
    the quietest, longest and nearest of the pauses heard around there (hear.py), if there's one near enough not to lose how the
    program opens. A tape without hours is parted at the best pause there is."""
    around = [s['pauses'] for s in stretches if s['for'] == 'meet' and abs(s['at'] + AROUND - at) < AROUND]
    pauses = sorted(around[0]) if around else []
    pips = [p[0] for p in pauses if PIP[0] <= p[1] <= PIP[1]]
    signal = max(([q for q in pips if 0 <= q - p <= SIGNAL and abs(q - p - round(q - p)) <= 0.15] for p in pips), key=len, default=[])
    if hours and len(signal) > 1:
        return round(signal[0], 1)
    near = [p for p in pauses if not hours or -EARLY <= p[0] - at <= LATE]
    return round(max(near, key=lambda p: p[2] + 4 * min(p[1], 3) - abs(p[0] - at) / (4 if hours else 15))[0], 1) if near else at


def heard():
    """What was heard of each tape (hear.py): {'item/file': [a stretch, ...]}."""
    with open(os.path.join(HERE, 'heard.json'), encoding='utf-8') as f:
        return json.load(f)


def cut(row):
    """A tape without its hours that's too long for one sitting, in equal parts."""
    n = -int(-row['d'] // LONGEST)
    return [{**row, 'part': row['part'] if k == 0 else '', 'a': row['a'] + row['d'] * k // n, 'd': row['d'] * (k + 1) // n - row['d'] * k // n} for k in range(n)]


def every():
    """Every tape of a pirate's: a row for each, or for each of its programs or days where one file has several. Its key has the
    second a program is said to begin at, and a the one it's cut at (met). lost: how many of its seconds have nobody on them."""
    fixed, silent, listened = fixes(), dead(), heard()
    for ident, item in whole().items():
        for path, secs, _, private in item.get('files', ()):
            fix = fixed.get(f'{ident}/{path}', {})
            if private or fix.get('out'):
                continue
            for part in fix.get('parts') or [{}]:
                own = {**fix, **part}
                if not (row := described(ident, path, secs, own)):
                    continue
                rows = divided(row, own['programs']) if 'programs' in own else [row] if row['hours'] else cut(row)
                known = [p[2:] for p in own.get('programs', ())[1:]]  # the second one is cut at, where what's said there shows it
                cuts = [row['a'], *(at[0] if at else met(listened.get(f'{ident}/{path}', ()), x['a'], row['hours']) for x, at in itertools.zip_longest(rows[1:], known)), row['a'] + row['d']]
                for x, a, z in zip(rows, cuts, cuts[1:], strict=False):
                    lost = sum(max(0, min(q, z) - max(p, a)) for p, q in silent.get(f'{ident}/{path}', ()))
                    if z - a - lost >= SHORTEST or fix.get('short'):
                        yield {**x, 'a': a, 'd': round(z - a, 1), 'lost': lost, 'key': f"{ident}/{path}" + (f"#{x['a']}" if x['a'] else '')}


def place(key, day):
    """Where a station broadcast from on a day, or in a month or a year; for a tape with no date, the last place it had."""
    places = STATIONS[key][1]
    return next(where for last, where in places if int(day[:4]) <= last) if day else places[0][1] if len(places) == 1 else 'in the North Sea'


if __name__ == '__main__':
    from collections import Counter
    T = list(every())
    hours = Counter()
    for x in T:
        hours[x['st']] += x['d'] / 3600
    print(len(T), 'tapes,', round(sum(hours.values())), 'hours;', sum(bool(x['day']) for x in T), 'dated,', sum(bool(x['hours']) for x in T), 'with their hours')
    for key, h in hours.most_common():
        print(f'{STATIONS[key][0]:24s}{h:8.1f}')
