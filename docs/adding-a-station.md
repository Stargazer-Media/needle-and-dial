# Adding a station

The steps that put Mission Control, the Jukebox and 6925 on the air, in order. Each is done on a branch, through a
pull request; a step that runs on GitHub's servers (anything that reaches the Archive) starts from the Actions tab on
that branch, and commits what it made to it.

## 1. Settle what it is

- [ ] Its key (the catalog's file name, `catalog/<key>.json`), band and frequency, call letters, name and one-line
  format. The frequency must be free on its band's dial.
- [ ] Check the call letters against the FCC's records, so the footer's "call letters are fictional" stays true:
  `python3 tools/callsigns.py --extra <CALL>`.
- [ ] Its clock: a program station on the quarter hour, a music station with sweepers between records, or a clock of
  its own (see [schedule.md](schedule.md)), and what fills its gaps.

## 2. Find its recordings

- [ ] A survey of what the Archive holds for it, in `research/<key>/`: `survey.py`, and `details.py` for each item's
  files, both through `research/archive.py` (which retries as the Archive asks and names the script in its user
  agent) and `research/scrub.py` (no e-mail addresses in what they save).
- [ ] Their workflows, `<key>-survey.yml` and `<key>-details.yml`, started by hand and saving through
  `save-results.yml` (see [workflows.md](workflows.md)). The `numbers-*` and `jukebox-*` ones are the pattern.
- [ ] A builder in `research/<key>/` that writes `catalog/<key>.json` from the survey, with what it leaves out and
  why where Matt can review it (6925's writes `curate.md`). If the titles come from uploaders or old labels, give it a
  word screen that stops without its list (see [screens.md](screens.md)).
- [ ] Add the builder to `tools/test_builders.py`, which checks it makes what is committed.

## 3. Put it in the schedule

- [ ] Its line in `src/stations.json`: `key`, `band`, `f`, `call`, `name`, `fmt`, `type` (`prog`, `music` or `feed`),
  `fill`, `say` (the line its voice audition reads), `motif` (its chime's three notes, after the voice in a break, and
  alone until its announcer is recorded), `tune` (its interval signal), `rights` (its note in the About section),
  `inks` and `face` (its poster's, step 4), and any rule of its own (`clock`, `longForm`, `songs`, `city`). A station
  that should reach the page a week at a time from a given Monday takes `start`.
- [ ] Its key in `ORDER` in `tools/ndlib.py`, so the build and the snapshots carry its catalog.
- [ ] A catalog of a new shape needs reading in the engine (`parseCatalog` in `src/engine/03-catalog.js`, and `buildStation` for its kind),
  with `tools/test_engine.js` auditing it; that test already audits every station's week by the rules in
  [schedule.md](schedule.md).
- [ ] Credit its sources in the README's Credits, and in its `rights` note.

## 4. Its poster

Every station is a poster ([DESIGN.md](../DESIGN.md)): the page prints it live, takes its colors, and makes its preset's
stamp, its row and its lock-screen picture from it. `tools/posters.py` needs numpy, Pillow, scipy and fontTools.

- [ ] Its four `inks`: a ground, two colors to set against it and a dark key ink, all of them old printing's (dull).
  The page's text is the key ink, so it has to read at 4.5:1 on the ground and on the paper, by day and by night, and
  the ground has to be 10 or more in CIE Lab from every other station's. `lead` is the color its call letters are in:
  1, the first, unless it says 2, and 3:1 or more on the ground. `tools/test_page_data.py` measures them all.
- [ ] Its call letters, in a typeface of their own under an open license, named in `face` for Credits to thank:
  `python3 tools/posters.py --letters <key> face.ttf`.
- [ ] Its picture: a building that is the station (the detectives' diner under a fedora, the space station's rocket on
  its pad), on a clear ground, 1,000 px or more, and its drawing: the same view in white lines on black, twice the
  size, with what is thin (a wire, a mast, a railing) in light grey, 75%.
  `python3 tools/posters.py --cut <key> picture.png drawing.png` parts them into the station's inks and prints the
  small ones. Until there is one, `cp posters/plain-plates.webp posters/<key>-plates.webp` and
  `python3 tools/posters.py <key>` give it a transmitter hut and its mast.
- [ ] `node tools/icons.js` draws its picture for the lock screen.

## 5. Its sound

- [ ] Measure its files: Actions, Measure a library, with the library `catalog`. It commits
  `catalog/measurements.json` and `catalog/levels.json` to the branch.
- [ ] Its licenses and credits: `tools/rights.py` runs on a branch that changes it (`rights.yml`) and every Sunday, and
  writes `catalog/rights.json`.
- [ ] Its announcer: draft lines as a file like `tools/voices/numbers-draft.json`, auditioned in every voice with
  `tools/voices/audition.py --lines` (the Voice audition workflow) and reviewed on a page from `tools/review/`. Then
  its block in `tools/voices/scripts.txt`, with its please-stand-by (a `trouble:` line), recorded by the Voice package workflow (`tools/voices/package.py`), and the
  takes Matt approves put on the air with `python3 tools/voices/approve.py <recording> <key> --takes ...`.
- [ ] Jingles, if it gets them: beds found and auditioned with `tools/jingles/beds.py` (the Jingle beds workflow), the
  pick in `tools/jingles/jingles.json`, and the ones Matt approves put on the air with `python3 tools/jingles/approve.py`.

## 6. Hear it, then launch it

- [ ] `python3 tools/build.py --next` writes `dist/next.html`: the live schedule with the new station on the dial.
  The label `preview` on the pull request puts it, and the branch's page, on the site for a phone (see
  [workflows.md](workflows.md)).
- [ ] Its update in `src/updates.json`, dated its first day: the Updates page has it under Coming up until then. With it
  goes a `popup`, which the radio's page shows once on that day, from midnight Eastern to midnight, to everyone who knew
  the site before, over the radio, with the station's poster to press ([playback.md](playback.md)):
  `"popup": {"id": "840", "stations": ["kotw", "wemp"], "text": "By day it's KOTW, …"}`. Its `id` is a name no other has
  had, since a browser keeps the ones it has closed. Its title is the update's, short enough for two lines on a phone,
  and its `text` has 280 letters at most: what the station is, for someone who has never heard of it. It waits by
  itself until all its `stations` are on the dial, so a launch that's hours late holds it back; one that slips by a day
  or more needs the update's date moved, or nobody sees it. Look it over before its day with `?popup=840` after the
  page's address, on a phone too; `tools/test_popups.js` opens each on eight screens. A feature as big as a station gets
  one the same way, with a `link` to its place on the page instead of stations: `["See the Radio Log", "#log"]`. Its day
  ends at midnight Eastern as well, so one that goes live in the evening is dated the day after.
- [ ] Merge. Saturday's draft takes the catalog as it stands, so the station airs from the Monday after.
- [ ] To bring it into a week already drafted: `python3 tools/snapshot.py --add <key> --week <Monday>`, which leaves
  every other station as drafted (see [runbook.md](runbook.md)).
