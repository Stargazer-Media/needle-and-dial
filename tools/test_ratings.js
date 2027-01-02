// SPDX-License-Identifier: MPL-2.0
// The ratings book's page (tools/ratings.py, src/ratings.js, docs/ratings.md), as built, in headless Chrome:
// node tools/test_ratings.js (build first with tools/build.py)
//
// The book is a stand-in here, with listeners made up so that each sum can be told beforehand, in Chicago on days of its
// own; nothing leaves this machine. The program that keeps the real one is tried by npm test in listeners/. It checks that
// the page opens with its key alone and says nothing without it, that its figures are the book's, by day, by week, by station
// and on the days the clocks change, that it asks each minute for what's new and no more, its controls by the keyboard, its
// file for a spreadsheet, and that axe-core finds nothing wrong with it.
//
// Needs Chrome (CHROME_PATH, or /usr/bin/google-chrome), playwright-core and axe-core. It prints each check and exits 1 if
// any fails.
const fs = require('fs');
const http = require('http');
const path = require('path');
let pw;
try { pw = require('playwright-core'); } catch (e) { pw = require('playwright'); }
const { pages } = require('./serve.js');

const ROOT = path.join(__dirname, '..'), HOUR = 3600000, KEY = 'a-key_made-up-for-this-test';
const { listeners } = JSON.parse(fs.readFileSync(path.join(ROOT, 'src', 'site.json'), 'utf8'));
const BOOK = `${listeners.replace('wss', 'https')}book`, AXE = fs.readFileSync(path.join(path.dirname(require.resolve('axe-core/package.json')), 'axe.min.js'), 'utf8');

// A book: for each hour, [its time in Chicago, { station: [hours listened, times tuned in, most at once] }, the most at once of
// all]. Wednesday's, and it's half past eight in the evening.
const hour = (at) => Math.floor(Date.parse(at) / HOUR);
const made = (hours, now = {}) => ({ now, hours: Object.fromEntries(hours.map(([at, s, all]) => [hour(at), { ...Object.fromEntries(Object.entries(s).map(([k, [h, ...x]]) => [k, [h * HOUR, ...x]])), '': [0, 0, all] }])) });
const NOW = '2027-02-17T20:30:00-06:00', WEEKS = made([
  ['2027-01-04T14:00-06:00', { laugh: [1 / 60, 1, 1] }, 1],
  ['2027-01-05T22:00-06:00', { midnight: [2, 2, 2] }, 2],
  ['2027-02-06T15:00-06:00', { jukebox: [10, 12, 14] }, 14],
  ['2027-02-15T09:00-06:00', { nocturne: [1, 1, 1] }, 1],
  ['2027-02-15T19:00-06:00', { whodunit: [3, 3, 4] }, 4],
  ['2027-02-17T19:00-06:00', { whodunit: [1.5, 2, 2], am558: [.5, 1, 1] }, 3],
  ['2027-02-17T20:00-06:00', { whodunit: [.5, 0, 1], gone: [7, 7, 7] }, 1], // and a station that isn't on the dial
], { whodunit: 2, am558: 1, gone: 7, '': 10 });

(async () => {
  const server = http.createServer(pages(path.join(ROOT, 'dist'))).listen(0), local = `http://localhost:${server.address().port}/ratings`;
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome', args: ['--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE localhost'] });
  // The page in a browser of its own, with every question it has asked the book. book: what answers it, which a check can change.
  async function open(at, { book = WEEKS, now = NOW, size = [1280, 900], scheme = 'light' } = {}) {
    const ctx = await browser.newContext({ viewport: { width: size[0], height: size[1] }, colorScheme: scheme, timezoneId: 'America/Chicago', locale: 'en-US', ...(size[0] < 500 ? { isMobile: true, hasTouch: true } : {}) }), page = await ctx.newPage();
    const r = { ctx, page, book, asked: [], wrong: [] };
    await ctx.addInitScript(() => addEventListener('securitypolicyviolation', (e) => console.error(`refused: ${e.effectiveDirective} ${e.blockedURI}`), true));
    await page.clock.install({ time: new Date(now) });
    await ctx.route(/^https:\/\//, (q) => {
      const said = q.request().postDataJSON(), headers = { 'access-control-allow-origin': '*' }; r.asked.push({ at: q.request().url(), ...said });
      if (!r.book) return q.abort();
      if (said.key !== KEY) return q.fulfill({ status: 403, headers });
      const hours = Object.entries(r.book.hours);
      return q.fulfill({ status: 200, headers, json: { now: r.book.now, first: hours.length ? +hours[0][0] : null, hours: Object.fromEntries(hours.filter(([n]) => +n >= said.from && +n < said.to)) } });
    });
    page.on('pageerror', (e) => r.wrong.push(String(e)));
    page.on('console', (m) => { if (m.type() === 'error' && /refused|Content Security/.test(m.text())) r.wrong.push(m.text()); });
    r.say = (id) => page.locator(`#${id}`).textContent();
    r.says = async (id, want) => { try { await page.waitForFunction(([i, w]) => document.getElementById(i).textContent === w, [id, want], { timeout: 4000, polling: 50 }); return true; } catch (e) { return false; } };
    r.kept = () => page.evaluate(() => [localStorage.getItem('needle-dial.ratings'), localStorage.getItem('needle-dial.own')]);
    r.press = (name) => page.getByRole('button', { name, exact: true }).click();
    r.sums = () => page.evaluate(() => [...document.querySelectorAll('#sums div')].map((d) => [...d.children].map((x) => x.textContent).join(' | ')));
    // A table's lines: what each is for, its totals, and its hours that say something, by the clock (19: 1.5)
    r.lines = (id) => page.evaluate((t) => [...document.getElementById(t).tBodies[0].rows].map((w) => [w.cells[0].innerText.replace(/\s+/g, ' ').trim(), ...[...w.cells].slice(1, -24).map((c) => c.textContent), [...w.cells].slice(-24).map((c, h) => (c.textContent ? `${h}: ${c.textContent}` : '')).filter(Boolean).join(', ')].join(' | ')), id);
    await page.goto(local + at); await page.evaluate(() => document.fonts.ready);
    return r;
  }
  const OPENS = `#${KEY}`, CHECKS = [], one = (name, go) => CHECKS.push([name, go]), bad = (what, got) => `${what}: ${JSON.stringify(got)}`, same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const ON = '3 radios are on right now: 2 on Whodunit 640 and 1 on 558.';

  one("without its key the page says that it's private, and asks for nothing", async () => {
    const r = await open(''); await r.page.clock.runFor(130000);
    return ((await r.say('now')) !== 'This page is private. It opens only with its owner’s own link.' || await r.page.locator('#book').isVisible() || r.asked.length || !same(await r.kept(), [null, null])) && bad('shut', [await r.say('now'), r.asked, await r.kept()]) || r;
  });
  one("a key that isn't the book's opens nothing, and isn't kept", async () => {
    const r = await open('#another-key-made-up-for-it');
    if (!await r.says('now', 'That link doesn’t open the ratings book. It’s private, and opens only with its owner’s own.')) return bad('said', await r.say('now'));
    await r.page.clock.runFor(130000);
    return (await r.page.locator('#book').isVisible() || r.asked.length !== 1 || r.page.url() !== local || !same(await r.kept(), [null, null])) && bad('shut', [r.asked, r.page.url(), await r.kept()]) || r;
  });
  one("its private link opens it: the key leaves the address, this browser keeps it, and its own radio is left out of the book", async () => {
    const r = await open(OPENS); if (!await r.says('now', ON)) return bad('said', await r.say('now'));
    if (r.page.url() !== local || !same(await r.kept(), [KEY, '1']) || !same(r.asked.map((x) => [x.at, x.key]), [[BOOK, KEY]])) return bad('opened', [r.page.url(), await r.kept(), r.asked]);
    if (await r.say('own') !== 'What you listen to in this browser is left out of the book.') return bad('own', await r.say('own'));
    await r.press('Put it in'); if (!same(await r.kept(), [KEY, null]) || await r.say('own') !== 'What you listen to in this browser is in the book, with everybody else’s.') return bad('put in', await r.kept());
    await r.page.goto(local); if (!await r.says('now', ON) || !same(await r.kept(), [KEY, null])) return bad('opened again, without the link', [await r.say('now'), await r.kept()]); // and the mark stays as it was left
    await r.press('Leave it out'); return !same(await r.kept(), [KEY, '1']) && bad('left out', await r.kept()) || r;
  });
  one("a day's figures are the book's: its sums, its stations with the most listened to first, and each hour's average", async () => {
    const r = await open(OPENS); await r.says('now', ON); const sums = await r.sums(), lines = await r.lines('each');
    if (await r.say('when') !== 'Wednesday, February 17' || !same(sums, ['Hours listened | 2.5', 'Listeners on average | 0.1', 'Most at once | 3 | 7 to 8 PM', 'Times tuned in | 3 | 50 minutes each'])) return bad('sums', [await r.say('when'), sums]);
    // half past eight: half an hour listened since eight is one listener
    if (!same(lines, ['All stations | 2.5 | 100% | 3 | 3 | 19: 2, 20: 1', 'WHOX Whodunit | 2 | 80% | 2 | 2 | 19: 1.5, 20: 1', '558 Pirate ships | 0.5 | 20% | 1 | 1 | 19: 0.5'])) return bad('stations', lines);
    const quiet = await r.say('quiet'); if (!/^Nobody listened to .*Nocturne.*, or .*\.$/.test(quiet) || /Whodunit|558|gone/.test(quiet)) return bad('quiet', quiet);
    const high = await r.page.evaluate(() => [...document.querySelectorAll('#each td.hour i')].map((i) => Math.round(i.getBoundingClientRect().height))); // to one scale
    return !same(high, [34, 23, 11]) && bad('bars', high) || r;
  });
  one("a week's are its days' together, and under them a station's own week, day by day", async () => {
    const r = await open(OPENS); await r.says('now', ON); await r.press('Week'); const sums = await r.sums(), lines = await r.lines('each');
    if (await r.say('when') !== 'The week of February 15' || !same(sums, ['Hours listened | 6.5', 'Listeners on average | 0.1', 'Most at once | 4 | Monday, 7 to 8 PM', 'Times tuned in | 7 | 56 minutes each'])) return bad('sums', [await r.say('when'), sums]);
    if (!same(lines, ['All stations | 6.5 | 100% | 7 | 4 | 9: 0.3, 19: 1.7, 20: 0.2', 'WHOX Whodunit | 5 | 77% | 5 | 4 | 19: 1.5, 20: 0.2', 'WNOT Nocturne | 1 | 15% | 1 | 1 | 9: 0.3', '558 Pirate ships | 0.5 | 8% | 1 | 1 | 19: 0.2'])) return bad('stations', lines);
    await r.page.locator('[data-at="each whodunit"]').click(); const by = await r.lines('by');
    if (await r.say('weekOf') !== 'Whodunit 640, the week of February 15' || !same(by, ['Monday February 15 | 3 | 3 | 4 | 19: 3', 'Tuesday February 16 | 0 | 0 | 0 | ', 'Wednesday February 17 | 2 | 2 | 2 | 19: 1.5, 20: 1'])) return bad("a station's", [await r.say('weekOf'), by]);
    return await r.page.evaluate(() => document.activeElement.dataset.at !== 'each whodunit' || document.activeElement.ariaPressed !== 'true') && 'the station pressed lost the focus' || r;
  });
  one('the days run from the first in the book to today, and what it has not read yet it asks for once', async () => {
    const r = await open(OPENS); await r.says('now', ON); const off = (name) => r.page.getByRole('button', { name, exact: true }).isDisabled(), first = r.asked[0];
    if (first.from !== hour('2027-01-18T00:00-06:00') || first.to !== hour(NOW) + 1) return bad('asked first', first);
    if (!await off('The day after') || await off('The day before')) return bad('today', 'a way on, or none back');
    const day = (name) => r.page.getByRole('button', { name, exact: true });
    if (await day('Saturday, February 6: 10 hours listened').locator('i').getAttribute('data-most') !== '10 h' || await day('Thursday, February 18: 0 hours listened').isEnabled()) return bad('days', 'the longest without its hours, or a day to come to press');
    await day('Monday, January 18: 0 hours listened').click(); if (r.asked.length !== 1 || !await r.says('quiet', 'Nobody was listening.')) return bad('a day it has', [r.asked.length, await r.say('quiet')]);
    await r.press('The day before'); if (!await r.says('when', 'Sunday, January 17') || r.asked.length !== 2 || r.asked[1].from !== hour('2026-12-14T00:00-06:00') || r.asked[1].to !== hour('2027-01-18T00:00-06:00')) return bad('the weeks before', [await r.say('when'), r.asked[1]]);
    await day('Tuesday, January 5: 2 hours listened').click(); await r.press('The day before'); const lines = await r.lines('each');
    if (!await off('The day before') || !same(lines, ['All stations | <0.1 | 100% | 1 | 1 | 14: ·', 'WHAH Laugh Line | <0.1 | 100% | 1 | 1 | 14: ·'])) return bad('the first day', lines); // one minute of one radio's
    if (!await day('Monday, January 4: under 0.1 hours listened').isEnabled()) return 'the first day without its name';
    await r.press('Week'); if (!await off('The week before') || await r.say('when') !== 'The week of January 4') return bad('the first week', await r.say('when'));
    await r.press('The week after'); await r.press('The week after'); return (!await r.says('when', 'The week of January 18') || r.asked.length !== 3 || r.asked[2].from < hour('2027-01-17T00:00-06:00')) && bad('back to the weeks it has', r.asked.slice(2)) || r;
  });
  one('each minute it asks for the newest hours alone, and keeps its place', async () => {
    const r = await open(OPENS); await r.says('now', ON); await r.page.locator('#each tr:nth-child(2) td.hour').nth(19).focus();
    r.book = made([['2027-01-04T14:00-06:00', {}, 0], ['2027-02-17T19:00-06:00', { whodunit: [1.5, 2, 2], am558: [1, 1, 1] }, 3], ['2027-02-17T20:00-06:00', { am558: [3, 5, 6] }, 6]], { am558: 6, '': 6 });
    await r.page.clock.runFor(60500); if (!await r.says('now', '6 radios are on right now, on 558.')) return bad('said', await r.say('now'));
    const lines = await r.lines('each'), tip = await r.say('tip'), at = await r.page.evaluate(() => document.activeElement.dataset.at);
    if (r.asked.length !== 2 || r.asked[1].from !== hour(NOW) - 1 || r.asked[1].to !== hour(NOW) + 1) return bad('asked', r.asked.slice(1));
    if (!/^558 Pirate ships \| 4 \| 73% /.test(lines[1]) || !/^WHOX Whodunit \| 1\.5 \| 27% /.test(lines[2])) return bad('figures', lines);
    return (at !== 'each whodunit 19' || !/^1\.5 on averageWhodunit 640, 7 to 8 PM/.test(tip)) && bad('place', [at, tip]) || r;
  });
  one("an hour says what's behind its figure: under the pointer, on a press and by the arrow keys", async () => {
    const r = await open(OPENS), tip = r.page.locator('#tip'), cell = (n, h) => r.page.locator(`#each tbody tr:nth-child(${n}) td.hour`).nth(h); await r.says('now', ON);
    if (await tip.isVisible()) return 'there before anything is asked';
    await cell(2, 19).scrollIntoViewIfNeeded(); await new Promise((ok) => setTimeout(ok, 200)); await cell(2, 19).hover(); const over = await tip.innerText(); if (over.split('\n').join(' | ') !== '1.5 on average | Whodunit 640, 7 to 8 PM | 2 at most, tuned in twice, 90 minutes in all') return bad('hover', over);
    await r.page.mouse.move(5, 5); if (await tip.isVisible()) return 'still there with the pointer gone';
    await cell(3, 19).click(); if (!/^0\.5 on average\n558, 7 to 8 PM\n1 at most, tuned in once, 30 minutes in all$/.test(await tip.innerText())) return bad('press', await tip.innerText());
    const keys = []; for (const k of ['ArrowUp', 'ArrowRight', 'ArrowUp', 'ArrowUp', 'ArrowRight']) { await r.page.keyboard.press(k); keys.push((await r.page.evaluate(() => document.activeElement.dataset.at)) + (await tip.isVisible() ? ` ${(await tip.innerText()).split('\n')[0]}` : '')); }
    if (!same(keys, ['each whodunit 19 1.5 on average', 'each whodunit 20 1 on average', 'each  20 1 on average', 'each  20 1 on average', 'each  21'])) return bad('keys', keys); // and nothing on an hour still to come
    const stops = await r.page.locator('#each [tabindex="0"]').count(); await r.page.keyboard.press('ArrowLeft'); await r.page.keyboard.press('Escape');
    return (stops !== 1 || await tip.isVisible()) && bad('stops for the keyboard, or Escape', stops) || r;
  });
  one('the days the clocks change have the hours they have', async () => {
    const all = (from, n) => Array.from({ length: n }, (_, i) => [new Date(Date.parse(from) + i * HOUR).toISOString(), { whodunit: [1, 0, 1] }, 1]);
    const spring = await open(OPENS, { now: '2027-03-15T12:00:00-05:00', book: made(all('2027-03-13T00:00-06:00', 47)) }); await spring.says('now', 'Nobody else is listening right now.'); await spring.press('The day before');
    const s = (await spring.lines('each'))[1].split(' | '), two = await spring.page.locator('#each tbody tr:nth-child(2) td.hour').nth(2).getAttribute('class');
    if (await spring.say('when') !== 'Sunday, March 14' || s[1] !== '23' || two !== 'hour not' || s.at(-1).split(', ').length !== 23 || /\b2: /.test(s.at(-1)) || !/\b1: 1, 3: 1,/.test(s.at(-1))) return bad('March 14, without its two o’clock', [s, two]);
    const fall = await open(OPENS, { now: '2027-11-08T12:00:00-06:00', book: made([...all('2027-11-07T00:00-05:00', 1), ['2027-11-07T01:00-05:00', { whodunit: [1, 0, 1] }, 1], ['2027-11-07T01:00-06:00', { whodunit: [2, 0, 2] }, 2]]) }); await fall.says('now', 'Nobody else is listening right now.'); await fall.press('The day before');
    const f = (await fall.lines('each'))[1].split(' | '); if (f[1] !== '4' || f.at(-1) !== '0: 1, 1: 1.5') return bad('November 7, with two of its one o’clock', f);
    spring.wrong.push(...fall.wrong); await fall.ctx.close(); return spring;
  });
  one('it saves every hour there is, in a file for a spreadsheet', async () => {
    const r = await open(OPENS); await r.says('now', ON); const [file] = await Promise.all([r.page.waitForEvent('download'), r.press('Save every hour as a spreadsheet')]), lines = fs.readFileSync(await file.path(), 'utf8').split('\n');
    const want = ['Hour,Station,Listeners on average,Minutes listened,Times tuned in,Most at once', '2027-01-04 14:00,Laugh Line 1240,0.017,1.0,1,1', '2027-01-05 22:00,Midnight 760,2.000,120.0,2,2', '2027-02-06 15:00,The Jukebox 1170,10.000,600.0,12,14', '2027-02-15 09:00,Nocturne 89.5,1.000,60.0,1,1', '2027-02-15 19:00,Whodunit 640,3.000,180.0,3,4', '2027-02-17 19:00,558,0.500,30.0,1,1', '2027-02-17 19:00,Whodunit 640,1.500,90.0,2,2', '2027-02-17 20:00,Whodunit 640,0.500,30.0,0,1', ''];
    return (file.suggestedFilename() !== 'needle-and-dial-ratings.csv' || !same(lines, want)) && bad(file.suggestedFilename(), lines) || r;
  });
  one("with the program gone it says so, keeps what it has, and opens by itself once it's back", async () => {
    const r = await open(OPENS, { book: null }), gone = 'The ratings book can’t be reached right now. It’s tried again every minute.';
    if (!await r.says('now', gone) || await r.page.locator('#book').isVisible()) return bad('said', await r.say('now'));
    r.book = WEEKS; await r.page.clock.runFor(60500); if (!await r.says('now', ON) || !same(await r.kept(), [KEY, '1'])) return bad('back', [await r.say('now'), await r.kept()]);
    r.book = null; await r.page.getByRole('button', { name: 'Monday, January 18: 0 hours listened' }).click(); await r.press('The day before');
    return (!await r.says('now', gone) || await r.say('when') !== 'Monday, January 18' || !await r.page.locator('#book').isVisible() || !same(await r.kept(), [KEY, '1'])) && bad('gone again', [await r.say('now'), await r.say('when')]) || r;
  });
  one('a book with nothing in it yet says so', async () => {
    const r = await open(OPENS, { book: made([]) }); if (!await r.says('now', 'Nobody else is listening right now.')) return bad('said', await r.say('now'));
    return (!same(await r.sums(), ['Hours listened | 0', 'Listeners on average | 0', 'Most at once | 0', 'Times tuned in | 0']) || await r.say('quiet') !== 'Nobody was listening.' || await r.page.locator('#back').isEnabled()) && bad('sums', await r.sums()) || r;
  });
  // On the inks alone, as tools/gate_c.js has the other pages: axe-core can't tell what's behind words on a picture.
  const flat = () => { document.documentElement.style.setProperty('--grain', 'none'); const s = document.styleSheets[0]; s.insertRule('.head::before,.head::after{content:none!important}', s.cssRules.length); };
  for (const size of [[1440, 900], [360, 740]]) for (const scheme of ['light', 'dark']) one(`axe-core finds nothing wrong at ${size[0]} px, ${scheme}, by day and by week, and nothing scrolls sideways but the tables`, async () => {
    const r = await open(OPENS, { size, scheme }), found = []; await r.says('now', ON);
    const wide = await r.page.evaluate(() => { const e = document.documentElement; return [e.scrollWidth - e.clientWidth, Math.round(e.scrollHeight - document.querySelector('body > footer').getBoundingClientRect().bottom - scrollY)]; });
    await r.page.evaluate(flat); await r.page.evaluate(AXE);
    for (const go of ['Day', 'Week']) {
      await r.press(go); await r.page.locator('#each tbody tr:nth-child(2) td.hour').nth(19).focus();
      found.push(...await r.page.evaluate(async () => (await window.axe.run(document, { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] }, resultTypes: ['violations'] })).violations.map((x) => `${x.id} (${x.nodes.length}: ${x.nodes.slice(0, 2).map((n) => n.target.join(' ')).join(', ')})`)));
    }
    return (found.length || wide.some((x) => x > 1)) && bad('found', [found, wide]) || r;
  });

  let failed = 0; const t0 = Date.now(), todo = [...CHECKS.entries()], out = [];
  await Promise.all(Array.from({ length: 4 }, async () => {
    for (let x; (x = todo.shift());) {
      const [i, [name, go]] = x; let r; try { r = await go(); } catch (e) { r = String(e).split('\n').slice(0, 3).join(' '); }
      if (typeof r !== 'string') { await r.ctx.close(); r = r.wrong.join('; '); }
      if (r) failed++; out[i] = `${r ? 'FAIL' : 'PASS'}  ${name}${r ? `\n      ${r}` : ''}`;
    }
  }));
  await browser.close(); server.close();
  console.log(`${out.join('\n')}\n${failed ? `${failed} of ${CHECKS.length} checks of the ratings book's page failed` : `all ${CHECKS.length} checks of the ratings book's page passed`} (${Math.round((Date.now() - t0) / 1000)} s)`);
  process.exitCode = failed ? 1 : 0;
})().catch((e) => { console.error(e); process.exit(1); });
