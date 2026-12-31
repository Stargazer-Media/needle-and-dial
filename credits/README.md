# Who wrote Needle & Dial

One person makes this site with Claude, an AI that comes in several models, and more than one of them has worked on it. This
folder keeps count of how much of the project each model has written, and how much people have: for the owner's own records,
and for anyone curious how the site was made.

| File | What it says |
|---|---|
| [`share.csv`](share.csv) | For every day on which the project changed, how many lines it had at the end of the day, and each writer's share of them |
| [`parts.csv`](parts.csv) | The same for the newest of those days, for each part of the project by itself |
| [`threads.csv`](threads.csv) | What each model did in each thread of work, and how much it wrote while at it |

GitHub shows each of them as a table, and a spreadsheet opens them.

## How it's counted

A line is by whoever wrote it last. Moving a line, or setting it further in, doesn't make it anyone else's.

- Claude's commits have named the model that made them since the first, on 25 November 2026, and their lines are that
  model's. One that names none, as many of its merges don't, goes with the last one before it that does. A commit
  without Claude's name on it is a person's.
- A line that a bot has changed, as Dependabot does when it raises a version number, is still by whoever wrote it. So is
  one changed by a commit that only swaps one word for another everywhere: those are listed in
  [`.git-blame-ignore-revs`](../.git-blame-ignore-revs), and GitHub's own view of who wrote a line passes over them too.
- What programs write is left out: the stations' catalogs, the weekly snapshots, the pictures `tools/icons.js` draws,
  the logs the tests read, the lists of exact package versions, the Impeccable plugin's copy of the design, and the
  research's data, with the reports its scripts make of it. A few of the research's tables are kept by hand. They're
  left out with the rest, because they hold times and file names.
- The recordings, the typefaces, other networks' logos, the licenses and this folder are left out too.

These are the parts:

| Part | What's in it |
|---|---|
| Schedule | The code that works out what every station plays at any moment, and the list of the stations |
| Page | The radio itself: the page, its look, the code that runs it, and the site's icon |
| Announcers | What the stations' announcers say, and the music picked to go under their jingles |
| News | What the newscasts say, and how the names in them are said |
| Tools | The programs that build the site, check the Archive's files, lay out the weeks, and record the voices and the jingles |
| Tests | The programs that check all of it |
| Research | The programs that search the Archive for things to play, and measure what they find |
| Notes | The READMEs, the docs, the design's own notes, and what the research found |
| Set-up | GitHub's workflows, and the settings of everything else |

`RULES`, at the top of [`tools/credits.py`](../tools/credits.py), says which files go where.

## What the lines don't show

- **Work that leaves no lines.** An audit reads all of the code and changes none of it, so Fable 5.2, which does the
  audits, has left none. Whatever was written and thrown away is gone as well, and so is all the thinking. `threads.csv`
  has that work, and the last row of `parts.csv` adds it up. It's counted in tokens, the pieces of words in which a
  model writes. The project's main chat, which hands the work out to the threads, isn't in it: it writes less than a
  thousandth as much as they do.
- **What the owner did.** The site is his, and he directs it: what it is, how it looks and works, what each station plays and
  when, every voice and jingle, picked by ear, and what stays off the air. None of that is in a table. Where Claude
  typed in words of his, the line counts as Claude's.
- **Who did the most.** A line that a later model touched is the later model's, however good the first one was. So the
  share of the earlier ones shrinks as the site goes on.

## Keeping it up to date

The lines look after themselves. Every night GitHub counts whatever days are missing and commits `share.csv` and
`parts.csv` to `main` (the [Who wrote what](../.github/workflows/credits.yml) workflow). To have it sooner: Actions, Who
wrote what, Run workflow. This does the same on your own machine, for what's committed there:

```
python3 tools/credits.py
```

It needs all of the repository's past: in a clone that has only the newest commits, run `git fetch --unshallow` before
it. After a change to what counts, or to how, delete `share.csv` first, and every day is counted again.

`threads.csv` is kept by hand, because no commit knows what is in it. When work from a thread goes to `main`, Claude
looks up in the thread's own record how many tokens each model has written there, and changes the thread's rows or adds
new ones at the end.

If you write something yourself and commit it, there is nothing else to do: a commit without Claude's name on it counts
as yours.
