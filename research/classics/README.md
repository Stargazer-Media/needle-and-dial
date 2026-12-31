# The classic series the first survey missed

The library survey of 4 December 2026 read only the Old Time Radio Researchers' sets, so a series they have no set of never
came up, however well known: The Shadow, Superman, Sherlock Holmes, The Cisco Kid. `research/library/otr.md` ends each
station's table with the names it looked for and didn't find. Laugh Line's were added first (`research/comedies/`). These
are Whodunit's, Midnight's, Rocket's and Prairie's (the owner's yes, 27 December 2026), on the air from the week of 4 January 2027.

`series.json` has a series each, with what its uploads need: `note`, at its top, says what each setting does. The scripts are
the comedies', given `--classics`:

    python3 research/comedies/find.py --classics         reads the Archive for them (library-survey.yml, part classics)
    python3 research/comedies/copies.py --classics       puts the copies of each broadcast together and counts them
    python3 research/comedies/hear.py 1 16 --classics    listens to the best of them (parts classicheard_1 to classicheard_16)
    python3 research/comedies/pick.py --classics         writes research/library/classicpicks.json.gz, the one to play of each
    python3 research/library/build.py otr                puts the picks into the stations' catalogs

## What's in

- **Whodunit**: The Fat Man, The Saint, Michael Shayne, The Adventures of the Thin Man, Sherlock Holmes, Bulldog Drummond, Gang
  Busters, Pete Kelly's Blues, Ellery Queen, Night Beat, Mystery Is My Hobby, Big Town, Crime Does Not Pay, Hercule Poirot, Charlie
  Chan and Mr. I. A. Moto, from the survey's list; and The Green Hornet, I Love a Mystery, Perry Mason, The FBI in Peace and War,
  Rocky Jordan, I Was a Communist for the FBI, Mr. Chameleon, Adventures by Morse, True Detective Mysteries, I Love Adventure,
  Official Detective, That Hammer Guy, Dick Tracy, The Avenger, It's a Crime, Mr. Collins, The Man from Homicide and The Shadow of
  Fu Manchu, which it hadn't looked for.
- **Midnight**: The Shadow, Lights Out, Quiet, Please, The Witch's Tale, The Hall of Fantasy, The Clock, The Haunting Hour, Arch
  Oboler's Plays, The Hermit's Cave, The Unexpected, Dark Venture, Creeps by Night, Mystery in the Air and Nightmare, from the
  list; and Chandu the Magician, Everyman's Theater, The Chase, The Strange Dr. Weird, Diary of Fate and Sleep No More.
- **Rocket**: The Adventures of Superman and Flash Gordon, from the list; and The Blue Beetle and Magic Island.
- **Prairie**: The Cisco Kid, Dr. Sixgun, Straight Arrow, Red Ryder, Bobby Benson, Hawk Larabee, Tom Mix, Tennessee Jed and The
  Silver Eagle, from the list; and Frontier Gentleman, Frontier Fighters, The American Trail, Horizons West and Sky King.
- **On the air already, with episodes missing**, so picked over again in full: Challenge of the Yukon (Sergeant Preston), Melody Ranch
  (Gene Autry) and The Roy Rogers Show on Prairie, Buck Rogers on Rocket, and Murder at Midnight. Murder and Mr. Malone, Tales of
  Tomorrow, Beyond Tomorrow, Tom Corbett and Exploring the Unknown, which the lists name too, were on the air by then and stay as
  they were.

## What's left out

- Too few of their broadcasts survive to keep a place in a week: Martin Kane, Johnny Madero, Tales of Fatima, Hearthstone of the Death
  Squad, Results Incorporated, Stay Tuned for Terror, Captain Starr of Space, Captain Video, Latitude Zero, Destination Space, Super
  Noodle, Death Valley Days, Hashknife Hartley and Rin Tin Tin. None turned up of The Sheriff or Wild Wild West.
- Names on the lists that turned out to be something else: Zane Grey (a novel read aloud), Out of This World, The Westerners and
  Riders of the Purple Sage (music), Hawk Durango (Hawk Larabee's first name) and Matt Dillon (Gunsmoke's audition). The Amazing
  Mr. Malone is Murder and Mr. Malone's later name, on Whodunit already.
- The Black Mass, KPFA's readings of the 1960s, isn't of the time the stations play.
- Rehearsals, auditions, fragments, remakes and re-creations of later years, records and television's soundtracks, as for the comedies.
  I Love a Mystery's sets mix in chapters of "The Temple of Vampires" that KALW in San Francisco made again in 1989, and Lights Out's
  mix in Arch Oboler's reissues of 1970 and 1971, which play only where the broadcast of 1942 or 1943 is lost.
- About fifty broadcasts that survive only as a later station played them again, with its host, its commercials or its messages:
  Red Ryder's of early 1945 (as KNX gave them in 1985), fourteen of The Cisco Kid's of 1953 and 1954 (with health messages of about
  1970), nine of Gang Busters' and eleven chapters of Perry Mason from a podcast. No name says so, only what's heard: `hear.py`
  marks a copy that a later host introduces (`later`), but not one with later commercials, which a search of the runs' logs finds.
- Australia's productions of the scripts, for The Shadow and Sherlock Holmes. Three series keep theirs, under their own dates (below).
- A broadcast the Archive has no usable copy of: each series' `out` says which, and why.

## Before changing one

- An upload's date is often wrong, or a rebroadcast's. `dates`, `wrong`, `several`, `same`, `aired` and `skip` have been worked out from the sets' own
  logs, the collectors' list of misdated recordings (OTR Errors), the radio index's titles and what's said in the recordings, so look
  there before adding a broadcast back. A series sent out on disc has no date of its own: each station played it when it liked.
- Some of the recordings are Sydney's, made later from the American scripts, though the uploads file them under the American
  broadcasts' dates: 49 of The Clock's 56 (Grace Gibson's, of 1955 and 1956) and 21 of The Fat Man's 31 (Artransa's, of 1954 and
  1955), which have the Australian dates and titles from the collectors' logs instead (australianotr.com.au, read 28 December
  2026), and 23 of The Witch's Tale's 40 (Mason Wood's, about 1941), which have no date, as none is known (`remade`). Each was told
  by its characters' names, by who is thanked at its end, or by how the series opened there.
- A change to how copies are put together (`index`, `sets`, `skip`, `dates`, `several`, `same`, `aired`, `not`, `apart`, `undated`), or to `wrong`, `again`,
  `hear` or `clock`, can leave a broadcast with a recording that hasn't been heard yet: run the listening again, which takes only
  those. `titles`, `rename`, `holiday`, `remade`, `fine` and `out` change nothing heard.
- An episode is kept for a holiday, off the year-round schedule, by its title or its date (`research/library/build.py`, `picked()`).
  `holiday` keeps one that only its story tells, such as Sherlock Holmes' "The Blue Carbuncle", a Christmas tale broadcast in
  March, and lets go of one whose title only seems to name a day.
- The evenings run by the quarter hour, so a copy that fits one is played before a better one that runs a little past it, if it's nearly
  as good (`clock`): a serial's chapters often go about both whole and with their commercials cut.
- Some copies are in `skip` though they're the right show, so that another stands in: fourteen shows' have 20 to 55 seconds of silence
  in them, most of it left blank for a station's own commercials (I Was a Communist for the FBI, The Cisco Kid), where another copy has none. The
  measuring that puts a show's loudness right (`catalog/measurements.json`) found them, as it does damaged spots (`hurt()`, `hear.py`).
- `src/stations.json` has the evenings: which series have a night or an hour of their own, and the Mondays the shorter ones join on
  (`later`).
