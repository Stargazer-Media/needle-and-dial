# What doesn't air, and the word screens

Needle & Dial keeps some recordings off the air for what they say. On some stations a word screen flags a title that
carries a slur, a caricature or a minstrel-show word. A title it flags stays off until the site's owner has listened to
the recording and cleared it, and then it plays as it is. Station by station:

| Station | What's kept off for what it says | Where it's written down |
|---|---|---|
| The Jukebox | Sides the Library of Congress files under "ethnic characterizations", which are dialect and blackface caricature; sides by minstrel troupes and blackface acts; sides with a slur or a minstrel-show word in the title; and a few held for their lyrics after a listen | [Each side held](../research/jukebox/held.json), [how many for each reason](../research/jukebox/left-out.json) and [the rules](../research/jukebox/catalog.py) |
| The Gramophone | Records with an offensive title or lyrics, or a title in dialect | [Each record held, and why](../research/gramophone/held.json) |
| Free Form, the Taper's Section | Nothing so far. Every title goes through the Gramophone's screen | [The list, which is empty](../research/library/held.json) |
| 6925 | Nothing. What its screen flags gets a listen and plays, under the warning on the radio's page | [What was cleared](../research/numbers/held.json) |
| 558, 87.9, 94.5 and 1562 | Nothing, under the same warning, and they have no screen | |
| Story Hour | A writer known for stories in dialect waits until one of them has been heard. It has no word screen | [The schedule](schedule.md#story-hour) |
| Every other station | Nothing, and they have no word screen: Whodunit, Midnight, Rocket, Prairie, Laugh Line, Mission Control, Nocturne, and WEMP and KOTW on 840 | |

The lists name each recording by its address at the Internet Archive, which has its title in it, slurs included. The
words the screens look for are the one part that isn't public.

A recording can also stay off for a reason that has nothing to do with what it says. The Jukebox's and the Gramophone's
lists above give these too:

- It's under US copyright, or may be. On Nocturne that goes for the work, its arrangement and its orchestration.
- Its file is broken, silent or cut short, or no copy of it is clear enough to follow. The [Saturday
  check](weekly.md) finds files that have broken since they were picked.
- It's a second copy, or a second take, of one that plays.
- It's one part of a record whose other parts are missing.
- It turned out to be another show, or another day's under the wrong date.
- It's kept for its season, as Christmas and Easter records are, and hymns for a program of sacred music.
- The Archive lets people stream it but not download it, and nobody has reviewed it yet.

Think a recording that plays shouldn't? Press Report by email under its title while it plays, or write to
reports@needleanddial.com.

## The word screens

Four catalogs were built with a word screen that keeps slurs, caricature and minstrel-show words off the air: 6925's,
the Jukebox's, the Gramophone's and the commercials'. The library build of 5 Dec screens what it adds to the Gramophone,
Free Form and the Taper's Section the same way.

The old-time radio stations (Whodunit, Midnight, Rocket, Prairie, Laugh Line) and Story Hour have no word list (the
owner's call, 5 Dec 2026, after hearing what the lists held there and clearing all of it): their builders read no list and
hold nothing by one. The same day three words came off the lists, which caught far more innocent titles than offensive
ones.

## The lists

- The lists are kept outside the repository, with the owner. They go in `~/screen/` (`6925.txt`, `jukebox.txt`,
  `gramophone.txt`, `commercials.txt`) or wherever `ND_SCREEN`, `ND_JUKEBOX_SCREEN`, `ND_GRAMOPHONE_SCREEN` and
  `ND_COMMERCIALS_SCREEN` point.
- The Jukebox and the Gramophone share one list since 2 Dec, word for word, read against titles only, since a group's
  own name is not a slur. Minstrel troupes and blackface acts are held by their performer name instead, a rule in the
  code (`TROUPE`), until they've been heard.

## The builders

- 6925's and the Jukebox's builders (`research/numbers/curate.py`, `research/jukebox/catalog.py`) screen what they add
  and stop without their list unless run with `--no-screen`, and so do the library build's `gramophone`, `freeform`
  and `tapers` parts (`research/library/build.py`, with the Gramophone's list); its `christmas` and `otr` parts have
  none.
- The Gramophone and the first commercials were made once, in the browser (`research/prototype/`). The commercials added on
  27 December 2026 (`research/spots/picks_otr.json`) were picked by what each one says, all of it read; the check below
  reads their file names and titles with the rest.
- A record heard and cleared for the air goes under `cleared`, with the reason, in its station's `held.json`
  (`research/numbers/`, `research/jukebox/`, `research/gramophone/`, and `research/library/` for Free Form and the
  Taper's Section), and one that's held stays listed there.

## The check

- `python3 tools/screen.py` checks all four catalogs, their holiday records included, against the lists, and warns
  when the Jukebox's and the Gramophone's differ. Run it when one of them changes, and in the monthly audit.
- It stops without the lists, names what it flags by item and file with the word blotted out, and lets stand what has
  been heard and cleared. CI can't run it, since the lists aren't in the repository.

## Screening a branch in a Codespace

1. Open a Codespace on the branch, and put the lists in `~/screen/`, outside the repository.
2. Run the builders whose catalogs the branch changes (`python3 research/numbers/curate.py`,
   `python3 research/jukebox/catalog.py`), then `python3 tools/screen.py`.
3. Commit what the builders wrote (the catalog, and 6925's `curate.md`, which then says it was screened) and push.
   Leave out anything else that changed, `package-lock.json` included.
