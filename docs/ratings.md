# The ratings book

A radio station lived by its ratings book, which said how many had been listening, hour by hour. This is the site's: for each
station and each hour, how long it was listened to, how many times somebody tuned it in, and the most listeners it had at once.
It's for the owner alone (2 January 2027).

## Reading it

It's a page of the site's, needleanddial.com/ratings. To anyone who finds it, it says that it's private and nothing more. It opens
with the owner's own link, which is that address with a key after a `#`.

- **Once in each browser.** The browser keeps the key, and the address loses it, so a picture of the page or its address, sent to
  somebody, lets nobody in. From then on needleanddial.com/ratings opens it there by itself.
- **The owner's own radio is left out.** Opening the link in a browser takes what's listened to in that browser out of the book,
  or the book would be mostly the owner listening. A button at the foot of the page puts it back in. The ticket on the radio still
  counts it. On an iPhone, the app on the Home Screen has a memory of its own, which the link can't reach, so that one counts.

The page has a day at a time, or a week. Press a station to see its week, day by day. Each hour's figure is how many were
listening on average: somebody there for half the hour is 0.5. The hours are by the clock of the device that shows them. "Save every
hour as a spreadsheet" gives every figure there is, in a file.

It counts radios, not people: one person with the radio on in two places is two.

## How it's kept

The program that counts the listeners keeps it, at Cloudflare ([listeners.md](listeners.md)): `listeners/book.js`. Nothing of it is
ever in this repository, which is public.

A radio tells that program its station, and a word after the station's key says what's to go in the book:

| A radio says | So |
|---|---|
| `whodunit new` | It was just tuned in. That's one more time, and its listening counts from now |
| `whodunit again` | It says its station over, on a connection made anew: the same listener, going on |
| `whodunit` | It's on the ticket and not in the book: the owner's own, or a page that was opened before there was one |
| nothing | It has left its station |

- **They're totals.** A radio's time is added to its station's for that hour, and that's all that's left of it. Nothing says which
  radio it was, or that two times were the same one.
- **It counts from ten seconds after a radio has stopped at a station** until it leaves, as the ticket does. One whose phone loses its
  signal has listened up to the last word from it, a minute or so before.
- **They're kept for good.** The privacy policy says what's kept, and that it isn't deleted. `tools/test_site_pages.py` holds it to that.
- **A page opened before the privacy policy said so isn't in it.** The word that puts a radio in the book came with the policy's new
  words, in the same build.

It costs nothing. What's new is written down ten seconds after the first of it, all at once, so at most some 9,000 times in a day, and
Cloudflare's free plan allows 100,000. Past that the whole program would stop until midnight in Greenwich, the count on the ticket
with it. A year comes to a few megabytes, of the gigabyte or more that the plan allows.

Somebody could write a program that passes for a radio, or for many. An hour has room for 64 stations (`MANY`), so one that makes
stations up fills nothing but that hour, and the page shows only those on the dial. But it could make a number bigger than it is.

## The key

The key is in the owner's link and nowhere else. What's in `listeners/wrangler.jsonc` (`KEY_SHA256`) is its SHA-256, by which the
program knows it, and which opens nothing. Keep the link out of this repository, its issues, its pull requests and its workflows'
logs: anyone can read them.

If it's lost, or somebody else has it, make another:

```sh
node -e "const c = require('crypto'), k = c.randomBytes(18).toString('base64url'); console.log('https://needleanddial.com/ratings#' + k + '\nKEY_SHA256 ' + c.createHash('sha256').update(k).digest('hex'))"
```

The first line is the new link. Put the second line's figure in `listeners/wrangler.jsonc`, in a pull request. A few minutes after it's
merged the old link opens nothing, in any browser, and the new one opens the same book.

## Previews

A branch's preview has the page too, and the same key opens it, but what it shows is the previews' own book: what has been listened to
on previews ([listeners.md](listeners.md)).

## Changing it

`npm test`, in `listeners/`, tries the program's part as Cloudflare would run it. `node tools/test_listeners.js` tries what a radio
says, and `node tools/test_ratings.js` the page, both in Chrome, the page with a book made up for it. The page is `tools/ratings.py` and
`src/ratings.js`.

**To stop it**, have the radio say its station's key alone (`src/page/10-company.js`), take the page out of `tools/build.py`, and in the
same pull request take it out of the privacy policy (`tools/site_pages.py`), with the day on it. What it has kept goes with the program,
if that's deleted at Cloudflare.
