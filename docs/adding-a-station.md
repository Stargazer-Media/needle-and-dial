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
  why where the owner can review it (6925's writes `curate.md`). If the titles come from uploaders or old labels, give it a
  word screen that stops without its list (see [screens.md](screens.md)).
- [ ] Dates in its titles have the month first, as everywhere a visitor reads one ("Monday, January 26, 2004"; the
  owner, 31 December 2026), whichever way its uploaders wrote them. `tools/test_dates.js` holds a pull request to it.
- [ ] Add the builder to `tools/test_builders.py`, which checks it makes what is committed.

## 3. Put it in the schedule

- [ ] Its line in `src/stations.json`: `key`, `band`, `f`, `call`, `name`, `fmt`, `type` (`prog`, `music` or `feed`),
  `fill`, `say` (the line its voice audition reads), `motif` (its chime's three notes, after the voice in a break, and
  alone until its announcer is recorded), `tune` (its interval signal), `rights` (its credits on the
  Stations page) and `note` (a line after them about what it plays, where that needs one), `inks` and `face` (its poster's, step 4), and any rule of its own (`clock`, `longForm`, `songs`, `city`). A station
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
- [ ] Its call letters, in a typeface of their own under an open license, named in `face` for the Stations page to thank:
  `python3 tools/posters.py --letters <key> face.ttf`.
- [ ] Its picture: a building that is the station (the detectives' diner under a fedora, the space station's rocket on
  its pad), on a clear ground, 1,000 px or more, and its drawing: the same view in white lines on black, twice the
  size, with what is thin (a wire, a mast, a railing) in light grey, 75%.
  `python3 tools/posters.py --cut <key> picture.png drawing.png` parts them into the station's inks and prints the
  small ones. Until there is one, `cp posters/plain-plates.webp posters/<key>-plates.webp` and
  `python3 tools/posters.py <key>` give it a transmitter hut and its mast.
- [ ] `node tools/icons.js` draws its picture for the lock screen, and the wide one that a link to it shows (`--links`
  draws those alone). The link is its number on the dial, `needleanddial.com/640`, and the build gives it one from the
  week before its first (`tools/site_pages.py`), when the press page has that picture of it as well.

## 5. Its sound

- [ ] Measure its files: Actions, Measure a library, with the library `catalog`. It commits
  `catalog/measurements.json` and `catalog/levels.json` to the branch.
- [ ] Its licenses and credits: `tools/rights.py` runs on a branch that changes it (`rights.yml`) and every Sunday, and
  writes `catalog/rights.json`.
- [ ] Its announcer: draft lines as a file like `tools/voices/numbers-draft.json`, auditioned in every voice with
  `tools/voices/audition.py --lines` (the Voice audition workflow) and reviewed on a page from `tools/review/`. Then
  its block in `tools/voices/scripts.txt`, with its please-stand-by (a `trouble:` line), recorded by the Voice package workflow (`tools/voices/package.py`), and the
  takes the owner approves put on the air with `python3 tools/voices/approve.py <recording> <key> --takes ...`.
- [ ] Jingles, if it gets them: beds found and auditioned with `tools/jingles/beds.py` (the Jingle beds workflow), the
  pick in `tools/jingles/jingles.json`, and the ones the owner approves put on the air with `python3 tools/jingles/approve.py`.
- [ ] Its emergency alerts, if it's an American station, it isn't a pirate, and they suit it. That's a standing order
  (the owner, 29 December 2026: "new American stations (excluding pirate stations) will have similar emergency alerts if
  appropriate"), so nobody has to ask for them. Which it gets, and what to change for them:
  [A new station's alerts](alerts.md#a-new-stations-alerts).

## 6. Hear it, then launch it

- [ ] `python3 tools/build.py --next` writes `dist/next.html`: the live schedule with the new station on the dial.
  The label `preview` on the pull request puts it, and the branch's page, on the site for a phone (see
  [workflows.md](workflows.md)).
- [ ] Its update in `src/updates.json`, dated its first day: its post on Updates, which the owner reads first, and its
  pop-up. [Say it's new](#say-its-new), below, says how. CI fails without it.
- [ ] The press page, brought up to date: its pictures of the radio, and a line on the station if a writer would want one
  ([how](#on-the-press-page)).
- [ ] Merge. Saturday's draft takes the catalog as it stands, so the station airs from the Monday after.
- [ ] To bring it into a week already drafted: `python3 tools/snapshot.py --add <key> --week <Monday>`, which leaves
  every other station as drafted (see [runbook.md](runbook.md)).

## Say it's new

Every new station, and every major feature, is announced twice, by two standing orders of the owner's, so nobody has to ask
for either:

- **In a post on Updates** (29 December 2026: "any new station or major update to the site (major enough that it would
  visibly alter/add functionality for users) automatically gets a post on the Updates page").
- **In a pop-up over the radio**, on its first day, to those who knew the site before ([playback.md](playback.md)) (28
  December 2026: "automatically create a pop-up message announcing new stations when they go live and new major features
  every time one is implemented").

Both are written with the station or the feature and go in with it, in the same pull request, as one update in
`src/updates.json`: a `date`, a `title`, its `text` (a paragraph, or a list of them), its `picture` and its `popup`.

By a third order, it goes [on the press page](#on-the-press-page) too, where a writer would want to know of it.

**The owner reads the post before the merge.** Paste its words in the thread, for him to copy and rewrite, with a picture of
it on the page ("The posts should be drafted before going live/being scheduled so I can review them and modify if
necessary", and "draft Update posts are sent to me here as text in addition to images", both 29 December 2026). He may
send back his own version, and that goes in. A slip in it, of the pen or of fact, is put right, and he's told of each.

**How a post is written** is by his rules of the same day, for his words as for a draft:

- **It has a picture**, where one fits ("posts should use images where appropriate"), and a new station's always has
  one: `"picture": {"name": "840", "alt": "…"}`, with what it shows in words (`alt`) for who can't see it. It's printed
  from the posters of the stations the post is about, by day and by night: give it a line in `POSTS`, in
  `tools/icons.js`, which says how, then `node tools/icons.js --posts 840`. If it looks as if it can be pressed, say
  where that goes (`"to": "feed.xml"`).
- **It has links** to what it names ("posts should use hyperlinks where appropriate"), written `[words](address)`. A
  station's address is its number on the dial, `[Whodunit 640](640)`, and opens the radio there. An account of the
  site's is its network's name, `[Facebook](Facebook)`.
- **The names of shows are in italics** ("proper names (such as the names of shows) should be italicized, in line with
  grammar rules"), written `*Gunsmoke*`. So are those of books, films, albums, newspapers and ships. An episode's, a
  song's or a story's is in quotation marks, and a station's, a person's or a character's is plain: the Shadow is on
  *The Shadow*.
- **A new station's ends with a ticket to it**, which opens the radio there ("for any post announcing a new station,
  include a button at the end that directly links to the new station"): `"stations": ["kotw", "wemp"]`. Two at one number
  share one.

Its `date` is the day it goes live, at 12:01 AM Eastern. Until then the page keeps it out of sight, so it can go in
weeks ahead (`"soon": true` lists it under Coming up in the meantime).

- **Several on one day go live together** (30 December 2026: "if there are multiple posts scheduled for a day, publish
  them all at 12:01 am Eastern"). They're on the page in the file's order, so the one that matters most goes at the top
  of its day's, as a new station's does. (On 11 January 2027 the welcome is over 840's.)
- **A new station's** is its first day, so that the post is there a minute after the station.
- **A feature's** is the day it's merged, so that its post goes live with it. If the merge slips to another day, date it
  again first. In the evening there isn't a day left for the pop-up. So the post keeps the day and has the pop-up's name
  (`"popup": "rss"`), and the pop-up goes in an entry of its own, dated the day after, with only a date and a `popup`,
  which then needs a title.
- **A feature that's merged ahead**, as a holiday's programs or the emergency alerts were, has the day listeners first
  have it.

The site's RSS feed has it soon after the page ([how](workflows.md#a-posts-day-in-the-rss-feed)). Once it's out, its
words can still be put right, but leave its date alone, and put another of that day above it, never under it: readers
know it by its date and its place from the bottom of that day's, and would show it again.

Each update is one of three things, and says which:

- **A major one has a `popup`.** A new station always is. So is a feature that people who listen every week would be
  sorry to have missed: a hundred series joining the dial, a holiday's programs, the stations' weather, the radio as an
  app. If in doubt, it's major.
- **One that another's pop-up speaks for has that one's name:** `"popup": "840"`. That's for updates of the same day that
  are one piece of news to a listener.
- **A small one says `"major": false`:** more of what's there already, one station's hour, a fix, a change of looks. Most
  of those need no post at all.

`tools/test_updates.py` fails a pull request with a new station that has no post and pop-up on its first day, a pop-up
without a post, or an update that is none of the three. On main it only warns, so a publish never waits for an
announcement.

To write a pop-up:

- `"popup": {"id": "840", "stations": ["kotw", "wemp"], "text": "By day it's KOTW, …"}`. The `id` is a name no other
  has had, since a browser keeps the ones it has closed.
- Its title is the update's, or one of its own (`"title"`) if that one is too long or the pop-up speaks for others too.
  Either is short enough for two lines.
- Its `text` has 280 letters at most: what this is, for someone who has never heard of it. A show's name is in italics
  here too.
- One or two `stations` are posters to press, and three to six are stamps. A feature that isn't on a few stations can
  have a `link` to its place on the page instead: `["See the Radio Log", "#log"]`.
- It shows for a day from 12:01 AM Eastern on its date, and never again. A station's waits by itself until all its
  `stations` are on the dial, so a launch that's hours late holds it back, but one that slips by a day or more needs the
  date moved, or nobody sees it.
- Two or three of the same day share the box, in the file's order, as on Updates. With three in it every station is a stamp,
  so that a computer shows the three titles at once, since closing the box closes them all. A phone scrolls to the third.
- Look it over with `?popup=840` after the page's address (`?popup=pirates,classics` for two), by day and by night, on
  a phone too. `tools/test_popups.js` opens each on nine screens, and those of a day together. It asks for a line to
  spare, since Safari may take one more for the same words than Chrome does.

Before it goes on the site:

- **Show the owner pictures of it, on a computer and on a phone, as soon as it's made** (the owner, 28 December 2026: "show me
  pop-ups when you generate them").
- **Go over it with [Impeccable](https://github.com/pbakaus/impeccable), and adjust what that finds** (the owner, the same
  day: "check each pop-up with Impeccable and make adjustments if necessary before they are pushed to the site"). Its
  scan and its measures run on the built page with the pop-up up, at 1280x800 and at 390x844: `impeccable detect
  --viewport 390x844 ADDRESS`, and `impeccable measure align --selector '#pop' --viewport 390x844 ADDRESS`. Its
  `clarify` pass is for the words and its `polish` pass for the whole. A new layout, as the first two and the first
  three to share a box were, gets its `critique` too, whose reviewer comes to them fresh: the first one saw that on a phone held
  sideways nothing showed there was a second announcement, which every check here had passed.

### On the press page

[needleanddial.com/press](https://needleanddial.com/press) is for whoever writes about the site (`press()` in
`tools/site_pages.py`). It's kept up to date with the dial (the owner, 2 January 2027: "remember to update the press page when we
add new features worth mentioning, or stations"), in the pull request that brings the station or the feature:

- **A new station** is counted by the build, which has its picture there as well, from the week before its first. By
  hand: the pictures of the radio, since it's on the dial in most of them and its poster is in one. Take them again with
  `tools/app_pictures.js press`, which says how, look at each for what was on, and put in those that changed. If there's
  something about it that a writer would pass on, it gets a line under Worth a mention.
- **A feature** gets a line there too, if a writer would pass it on, and where it changes how the radio looks, the
  pictures with it in them are taken again.

The owner sees a new line before the merge, as he does a post.
