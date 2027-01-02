// SPDX-License-Identifier: MPL-2.0
// The radio in the hand, on the built page in headless Chrome: what a finger, a mouse, a wheel and a few keys do to the
// dial, the knob, the volume and the presets; the ways around the site while the radio plays; and how the first screen,
// the poster and the ticket fit. The keyboard and the screen reader are Gate C's (tools/gate_c.js), and what's heard is
// the playback checks' (tools/test_playback.js). Each of these was wrong, or nearly, when the design was gone over in
// December 2026: a needle that ran ahead of the finger, a scroll that retuned the radio, a link that turned it off.
//
//   node tools/test_controls.js [words]     (only the checks whose names hold the words; build first with tools/build.py)
//
// Archive audio is answered with silence, so it runs offline. Needs Chrome (CHROME_PATH, or /usr/bin/google-chrome)
// and playwright-core. It prints each check and exits 1 if any fails.
const fs = require('fs');
const http = require('http');
const path = require('path');
let pw;
try { pw = require('playwright-core'); } catch (e) { pw = require('playwright'); }
const noPopups = require('./no_popups.js');
const { pages } = require('./serve.js');

const root = path.join(__dirname, '..', 'dist');
const SCREENS = { phone: [390, 844], tablet: [820, 1180], desk: [1440, 900] };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
// A minute of silence, for every recording the page asks the Archive for.
const SILENCE = (() => { const sr = 8000, n = sr * 60, b = Buffer.alloc(44 + n * 2); b.write('RIFF', 0); b.writeUInt32LE(36 + n * 2, 4); b.write('WAVEfmt ', 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22); b.writeUInt32LE(sr, 24); b.writeUInt32LE(sr * 2, 28); b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write('data', 36); b.writeUInt32LE(n * 2, 40); return b; })();
async function until(ask, ms = 4000) { const t = Date.now(); for (;;) { const v = await ask(); if (v || Date.now() - t > ms) return v; await sleep(50); } }

// ---- What a check asks of the page. A radio is the page with the set on and tuned to a station.
const freq = (page) => page.evaluate(() => Math.round(window.SKY.R.f[window.SKY.R.band] * 10) / 10);
const volume = (page) => page.evaluate(() => Math.round(window.SKY.R.vol * 100));
const scrolled = (page) => page.evaluate(() => Math.round(scrollY));
const tuned = (page) => page.evaluate(() => (window.SKY.TUNED ? window.SKY.TUNED.call : ''));
const needleAt = (page) => page.evaluate(() => { const r = document.querySelector('#needle').getBoundingClientRect(); return r.left + r.width / 2; });
const boxOf = (page, sel) => page.evaluate((s) => { const r = document.querySelector(s).getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: r.height, cx: r.left + r.width / 2, cy: r.top + r.height / 2 }; }, sel);
// The middle of everything a selector finds, with what it says: the dial's names, its stations, the volume's dots.
const spots = (page, sel) => page.evaluate((s) => [...document.querySelectorAll(s)].map((e) => { const r = e.getBoundingClientRect(); return { says: e.textContent, x: r.left + r.width / 2, y: r.top + r.height / 2, w: r.width }; }), sel);
// A pointer that goes down, moves and comes up: the mouse on a computer, a finger (or two) on a phone or a tablet.
async function handOn(ctx, page, finger) {
  if (!finger) return { down: async (x, y) => { await page.mouse.move(x, y); await page.mouse.down(); }, move: (x, y) => page.mouse.move(x, y), up: () => page.mouse.up() };
  const cdp = await ctx.newCDPSession(page), send = (type, ...at) => cdp.send('Input.dispatchTouchEvent', { type, touchPoints: at.map(([x, y], id) => ({ x, y, id })) });
  return { down: (x, y) => send('touchStart', [x, y]), move: (x, y) => send('touchMove', [x, y]), up: () => send('touchEnd'), pinch: (type, ...two) => send(type, ...two) };
}
async function press(hand, x, y) { await hand.down(x, y); await sleep(30); await hand.up(); }
// Along a line in steps, as a hand goes.
async function drag(hand, [x0, y0], [x1, y1], steps = 24) {
  await hand.down(x0, y0); await sleep(30);
  for (let i = 1; i <= steps; i++) { await hand.move(x0 + (x1 - x0) * i / steps, y0 + (y1 - y0) * i / steps); await sleep(12); }
}

// The next program in the Radio Log that hasn't begun, whose time gets the id "tried": today's or, late in the day, the first
// that tomorrow shows. What its calendar should be told comes from the schedule itself, not from the log's own words.
const toCome = async (page) => {
  // The Jukebox's records come in last, and the log is drawn again with them: on a busy machine a listing picked before that
  // was gone by the time it was pressed (2 January 2027).
  await page.waitForFunction(() => window.SKY.STATIONS.some((S) => S.key === 'jukebox'));
  const next = () => page.evaluate(() => {
    const b = [...document.querySelectorAll('.rl-at')].find((e) => e.getClientRects().length && e.parentNode.dataset.at > Date.now() / 1000 + 90); if (!b) return null;
    b.id = 'tried'; b.scrollIntoView({ block: 'center', behavior: 'instant' });
    const { STATIONS, SCH } = window.SKY, li = b.parentNode, { at, end } = li.dataset, S = STATIONS.find((x) => x.key === li.querySelector('.rl-call').dataset.tune), { seg } = SCH.at(S, +at + 1), mins = Math.max(1, Math.round((end - at) / 60)), from = Math.floor(at / 60) * 60;
    const utc = (t) => new Date(t * 1000).toISOString().slice(0, 19).replace(/[-:]/g, '') + 'Z', figure = S.band === 'FM' ? S.f.toFixed(1) : String(S.f);
    return { title: li.querySelector('a').textContent, piece: seg.t, at, mins, from: utc(from), to: utc(from + mins * 60), time: new Date(at * 1000).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }), f: figure.replace(/\.0$/, ''), on: S.name === S.call ? (S.band === 'SW' ? `${figure} kHz shortwave` : `${figure} ${S.band}`) : `${S.name} ${figure}` };
  });
  const today = await next(); if (today) return today;
  await page.click('#rlDays button[data-day="1"]'); return next();
};

// ---- The checks: a name, the screens each runs on, and what it does on a radio of its own. It returns what's wrong, or nothing.
const CHECKS = [
  ['a finger or a mouse drags the dial with the needle under it', ['phone', 'tablet', 'desk'], async ({ page, hand, wide }) => {
    const dial = await boxOf(page, '#tuneDial'), from = await needleAt(page), to = from + wide * .3;
    await drag(hand, [from, dial.cy], [to, dial.cy]);
    const under = await until(async () => Math.abs(await needleAt(page) - to) < 3, 1500), at = await needleAt(page); await hand.up();
    return !under && `the pointer at ${Math.round(to)} px, the needle at ${Math.round(at)}`;
  }],
  ["the needle's ring, over the dial's edge, drags the same way", ['phone', 'desk'], async ({ page, hand, wide }) => {
    const dial = await boxOf(page, '#tuneDial'), y = dial.y - 6, from = await needleAt(page) + 4, to = from + wide * .15;
    await drag(hand, [from, y], [to, y]);
    const under = await until(async () => Math.abs(await needleAt(page) - to) < 8, 1500), at = await needleAt(page); await hand.up();
    return !under && `the pointer at ${Math.round(to)} px, the needle at ${Math.round(at)}`;
  }],
  ...['#poster', '#tuneDial'].flatMap((where) => [
    [`a scroll that starts on ${where} and leans keeps the station`, ['phone'], async ({ page, hand }) => {
      const b = await boxOf(page, where), f0 = await freq(page), y = b.y + b.h * .6;
      await drag(hand, [220, y], [220 + 120, y - 145]); await hand.up(); await until(async () => await scrolled(page) > 60, 1500); await sleep(200);
      const f1 = await freq(page), down = await scrolled(page);
      return (f1 !== f0 || down < 60) && `${f0} became ${f1}, scrolled ${down} px`;
    }],
    [`two fingers on ${where} zoom the page and keep the station`, ['phone'], async ({ page, hand }) => {
      const { cy } = await boxOf(page, where), f0 = await freq(page);
      await hand.pinch('touchStart', [170, cy], [210, cy]);
      for (let i = 1; i <= 20; i++) { await hand.pinch('touchMove', [170 - i * 4, cy], [210 + i * 4, cy]); await sleep(16); }
      await hand.pinch('touchEnd'); await sleep(300);
      const zoom = await page.evaluate(() => visualViewport.scale), f1 = await freq(page);
      return (zoom < 1.1 || f1 !== f0) && `zoomed ${zoom.toFixed(2)} times, ${f0} became ${f1}`;
    }]]),
  ['a tap beside a station gets it', ['phone'], async ({ page, hand }) => {
    const dial = await boxOf(page, '#tuneDial'), stops = await spots(page, '#dialSvg .act .stn'), wrong = [];
    // On a side where the next station is too far off for the tap to mean that one: the first such place on the dial, the middle one and the last.
    const clear = stops.flatMap(({ x }, i) => [-12, 12].filter((off) => !stops[i + Math.sign(off)] || Math.abs(stops[i + Math.sign(off)].x - x) > 30).map((off) => [x, off]));
    for (const [x, off] of [0, .5, 1].map((k) => clear[Math.round(k * (clear.length - 1))])) {
      await press(hand, x + off, dial.y + dial.h * .45);
      if (!await until(async () => Math.abs(await needleAt(page) - x) < 1.5 && await tuned(page), 2500)) wrong.push(`${off} px from the station at ${Math.round(x)}: the needle went to ${Math.round(await needleAt(page))}`);
    }
    return wrong.join('; ');
  }],
  ["a press anywhere on a station's name on the dial tunes to it", ['tablet', 'desk'], async ({ page, hand }) => {
    const wrong = [];
    for (const n of await spots(page, '#dialSvg .c')) for (const part of [-.4, .4]) {
      await press(hand, n.x + part * n.w, n.y);
      if (!await until(async () => await tuned(page) === n.says)) wrong.push(`${n.says} gave ${await tuned(page) || 'nothing'}`);
    }
    return wrong.join('; ');
  }],
  ["a press on a band's name, at the end of its line, switches to it", ['phone', 'desk'], async ({ page, hand }) => {
    const fm = (await spots(page, '#dialSvg .bn')).find((s) => s.says === 'FM');
    await press(hand, fm.x, fm.y);
    return !await until(() => page.evaluate(() => window.SKY.R.band === 'FM'), 2000) && 'still on another band';
  }],
  ['half a turn of the knob goes a sixth of the band', ['phone', 'desk'], async ({ page, hand }) => {
    const k = await boxOf(page, '#tuneKnob'), rim = (turn) => [k.cx + k.w * .38 * Math.sin(turn), k.cy - k.w * .38 * Math.cos(turn)], f0 = await freq(page);
    await hand.down(...rim(0));
    for (let i = 1; i <= 36; i++) { await hand.move(...rim(Math.PI * i / 36)); await sleep(6); }
    const right = await until(async () => Math.abs(await freq(page) - f0 - 1170 / 6) < 12, 1500), f1 = await freq(page); await hand.up();
    return !right && `${f0} became ${f1}`;
  }],
  ["the volume goes to the dot that's pressed", ['phone', 'desk'], async ({ page, hand }) => {
    const dots = await spots(page, '#volKnob circle'), wrong = [];
    for (const n of [2, 5, 9, 10]) { await press(hand, dots[n - 1].x, dots[n - 1].y); if (!await until(async () => await volume(page) === n * 10, 1500)) wrong.push(`dot ${n} gave ${await volume(page)} percent`); }
    return wrong.join('; ');
  }],
  ['a swipe up over the volume scrolls the page and leaves the sound', ['phone'], async ({ page, hand }) => {
    const v = await boxOf(page, '#volKnob'), v0 = await volume(page);
    await drag(hand, [v.cx, v.cy], [v.cx + 25, v.cy - 200]); await hand.up(); await until(async () => await scrolled(page) > 60, 1500); await sleep(200);
    const v1 = await volume(page), down = await scrolled(page);
    return (v1 !== v0 || down < 60) && `${v0} percent became ${v1}, scrolled ${down} px`;
  }],
  ['a wheel on its way down the page passes the knob and the volume by', ['desk'], async ({ page }) => {
    const wrong = [];
    for (const sel of ['#tuneKnob', '#volKnob']) {
      const b = await boxOf(page, sel), was = [await freq(page), await volume(page)].join();
      await page.mouse.move(b.cx, b.y - 300);
      for (let i = 0; i < 12; i++) { await page.mouse.wheel(0, 100); await sleep(50); }
      const past = await until(async () => await scrolled(page) > 900, 2000), is = [await freq(page), await volume(page)].join();
      if (!past || is !== was) wrong.push(`${sel}: ${was} became ${is}, scrolled ${await scrolled(page)} px`);
      await page.evaluate(() => scrollTo({ top: 0, behavior: 'instant' })); await sleep(700); // a wheel's turn is over once it has been still a while
    }
    return wrong.join('; ');
  }],
  ["and turns the volume once it's been pressed", ['desk'], async ({ page, hand }) => {
    const b = await boxOf(page, '#volKnob'); await press(hand, b.cx, b.cy);
    const v0 = await volume(page); await page.mouse.wheel(0, 100); await until(async () => await volume(page) < v0, 1500); await sleep(200);
    return (await volume(page) >= v0 || await scrolled(page) > 0) && `${v0} percent became ${await volume(page)}, scrolled ${await scrolled(page)} px`;
  }],
  ['no figure off the scale shows on the way to a station', ['desk'], async ({ page }) => {
    await page.evaluate(() => {
      const num = document.querySelector('#num'), scale = { AM: [530, 1700], FM: [87.5, 108], MHz: [5.8, 10] }; window.__off = '';
      new MutationObserver(() => { const [, f, unit] = /(-?[\d.]+)\s*(AM|FM|MHz)/.exec(num.textContent) || []; if (unit && (f < scale[unit][0] || f > scale[unit][1])) window.__off = `${f} ${unit}`; }).observe(num, { childList: true, subtree: true, characterData: true });
    });
    for (const key of ['tapers', 'numbers', 'rocket', 'nocturne', 'midnight', 'laugh']) { await page.evaluate((k) => document.querySelector(`#rows .row[data-key="${k}"]`).click(), key); await sleep(260); }
    return await page.evaluate(() => window.__off);
  }],
  ['a preset pressed or saved from the keyboard keeps the focus', ['desk'], async ({ page }) => {
    const on = () => page.evaluate(() => document.activeElement.dataset.slot || document.activeElement.tagName), got = [];
    await page.focus('#presets button[data-slot="2"]'); await page.keyboard.press('Enter'); await sleep(1200); got.push(await on());
    await page.keyboard.press('Shift+Digit3'); await sleep(200); got.push(await on());
    return got.join() !== '2,2' && `the focus went to ${got.join(', then ')}`;
  }],
  ["the Radio Log's list of stations keeps its own keys", ['desk'], async ({ page }) => {
    const f0 = await freq(page); await page.focus('#rlStation');
    await page.keyboard.press('Space'); await sleep(150); await page.keyboard.press('Escape'); await page.keyboard.press('6'); await sleep(900);
    const on = await page.evaluate(() => window.SKY.R.on), f1 = await freq(page);
    return (!on || f1 !== f0) && (on ? `6 took the dial from ${f0} to ${f1}` : 'Space turned the radio off');
  }],

  // A program reminder (src/page/17-reminders.js): in the Radio Log the time of a program still to come asks which calendar
  // to put it in, and what Google's is sent and what the file holds are both the listing's own.
  ["a program still to come has its time for a button, which puts it in the listener's calendar", ['phone', 'desk'], async ({ ctx, page, hand, base }) => {
    const odd = await page.evaluate(() => { const t = Date.now() / 1000; return [...document.querySelectorAll('#rlBody li')].filter((li) => Math.abs(li.dataset.at - t) > 40 && !!li.querySelector('.rl-at') !== li.dataset.at > t).map((li) => li.textContent); });
    if (odd.length) return `${odd.length} listings have a button that shouldn't, or none that should: ${odd[0]}`;
    const show = await toCome(page), b = await boxOf(page, '#tried'), f0 = await freq(page), wrong = [], sheet = () => page.evaluate(() => { const q = (s) => document.querySelector(s), g = new URL(q('#calGoogle').href); return { open: q('#cal').open, held: document.activeElement.id, text: q('#cal').innerText, google: g.origin + g.pathname, asks: Object.fromEntries(g.searchParams), new: q('#calGoogle').target, file: q('#calFile').textContent }; });
    if (b.w < 44 || b.h < 44) wrong.push(`the button is ${Math.round(b.w)} by ${Math.round(b.h)} px`);
    await press(hand, b.x + b.w / 2, b.y + b.h / 2); await sleep(700); const up = await sheet();
    if (!up.open || up.held !== 'calh' || ![show.title, show.on, show.time, `${show.mins} min`].every((x) => up.text.includes(x))) wrong.push(`for ${JSON.stringify(show)} the sheet is ${JSON.stringify(up)}`);
    const name = `${show.title} on ${show.on}`, says = `Tune in to ${show.on}: ${base}${show.f}`;
    if (up.google !== 'https://calendar.google.com/calendar/render' || up.new !== '_blank' || up.asks.action !== 'TEMPLATE' || up.asks.text !== name || up.asks.dates !== `${show.from}/${show.to}` || up.asks.details !== says) wrong.push(`Google's is asked for ${JSON.stringify(up.asks)}`);
    const spot = await boxOf(page, '#calFile'), [saved] = await Promise.all([page.waitForEvent('download', { timeout: 5000 }), press(hand, spot.cx, spot.cy)]), text = fs.readFileSync(await saved.path(), 'utf8');
    const lines = text.replace(/\r\n /g, '').split('\r\n'), has = (x) => lines.includes(x), plain = (x) => x.replace(/[\\;,]/g, '\\$&');
    for (const x of [`DTSTART:${show.from}`, `DTEND:${show.to}`, `SUMMARY:${plain(name)}`, `DESCRIPTION:${plain(says)}`, `URL:${base}${show.f}`, 'TRIGGER:-PT10M']) if (!has(x)) wrong.push(`the file has no ${x}: ${text}`);
    if (!/\.ics$/.test(saved.suggestedFilename())) wrong.push(`the file is ${saved.suggestedFilename()}`);
    const after = await sheet(); if (!after.open || !/^Saved/.test(after.file)) wrong.push(`once the file is saved, the sheet is ${JSON.stringify(after)}`);
    // The keys work the sheet, not the radio under it, and Escape goes back to the time.
    await page.keyboard.press('ArrowRight'); await page.keyboard.press('3'); await page.evaluate(() => document.querySelector('#calh').focus()); await page.keyboard.press('Space'); await page.keyboard.press('Escape'); await sleep(200);
    if (!await page.evaluate(() => !document.querySelector('#cal').open && document.activeElement.id === 'tried' && window.SKY.R.on) || await freq(page) !== f0) wrong.push(`Escape left the sheet ${(await sheet()).open ? 'up' : 'closed'}, the focus on ${await page.evaluate(() => document.activeElement.outerHTML.slice(0, 60))} and the radio on ${await freq(page)}, from ${f0}`);
    // Two presses in a row open it once; one beside it closes it; and Google's own closes it too, in a tab of its own.
    const twice = async () => { const t = await boxOf(page, '#tried'); await press(hand, t.cx, t.cy); await sleep(120); await press(hand, t.cx, t.cy); await sleep(700); return (await sheet()).open; };
    if (!await twice()) wrong.push('two presses in a row opened the sheet and closed it');
    await press(hand, 6, 6); await sleep(200); if ((await sheet()).open) wrong.push("a press beside the sheet didn't close it");
    await ctx.route(/calendar\.google\.com/, (r) => r.fulfill({ status: 200, contentType: 'text/html', body: 'Google Calendar' }));
    await page.click('#tried'); await sleep(700); await page.focus('#calGoogle'); const [tab] = await Promise.all([ctx.waitForEvent('page'), page.keyboard.press('Enter')]); await tab.waitForLoadState(); await sleep(200);
    if (!tab.url().startsWith('https://calendar.google.com/') || (await sheet()).open || !await page.evaluate(() => window.SKY.R.on)) wrong.push(`Google's opened ${tab.url().slice(0, 60)}, with the sheet ${(await sheet()).open ? 'still up' : 'closed'}`);
    return wrong.join('; ');
  }],
  // Safari opens a calendar file in the phone's own calendar only if it's followed as a link, and the page mustn't go with it.
  ["on an iPhone its own calendar comes first, by a link and not a download, and the page stays", ['phone'], async ({ ctx, base }) => {
    const own = await ctx.newPage(); await own.addInitScript(() => Object.defineProperty(navigator, 'userAgent', { get: () => 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1' }));
    await own.goto(base); await own.waitForFunction(() => window.SKY && document.querySelector('#rlBody li')); await toCome(own); await own.click('#tried'); await sleep(700);
    const ways = await own.evaluate(() => { window.__same = true; return [...document.querySelectorAll('.cal-to a')].map((a) => [a.textContent, a.hasAttribute('download'), a.target, a.href.split(':')[0]].join()); });
    if (ways.join(' ') !== 'Apple Calendar,false,,blob Google Calendar,false,_blank,https') return `it has ${ways.join(' and ')}`;
    await own.click('#calFile'); await sleep(600); const [same, open] = await own.evaluate(() => [window.__same, document.querySelector('#cal').open]);
    return (!same || open) && `after Apple's, the page is ${same ? 'there' : 'gone'} and the sheet ${open ? 'still up' : 'closed'}`;
  }],
  ["a program's time stops being a button once it begins, unless the keyboard is on it", ['desk'], async ({ ctx, base }) => {
    const own = await ctx.newPage(); await own.clock.install(); await own.goto(base); await own.waitForFunction(() => window.SKY && document.querySelector('#rlBody li'));
    const at = Number((await toCome(own)).at), look = () => own.evaluate((t) => { const li = [...document.querySelectorAll('#rlBody li')].filter((x) => +x.dataset.at === t); return [li.length, li.filter((x) => x.querySelector('.rl-at')).length, document.activeElement.id].join(); }, at), was = await look();
    await own.focus('#tried'); await own.clock.fastForward((at + 2) * 1000 - await own.evaluate(() => Date.now())); await own.clock.runFor(31000); const held = await look();
    await own.evaluate(() => document.activeElement.blur()); await own.clock.runFor(31000); const now = await look(), n = was.split(',')[0];
    return (was !== `${n},${n},` || !held.endsWith(',1,tried') || now.split(',')[1] !== '0') && `listings at its time, with a button, and the focus: ${was} before; ${held} as it began; ${now} after`;
  }],
  ["a calendar file's lines are no longer than the standard allows, with no letter cut in two", ['desk'], async ({ page }) => {
    const name = 'Čapek; “R.U.R.”, in C\\D: ' + 'Dvořák’s Rusalka 人形 🎃 '.repeat(8) + 'on 87.9 FM', text = await page.evaluate((x) => window.SKY.calendarFile({ id: 'a@b', name: x, says: x, url: 'https://needleanddial.com/87.9', from: 1799000000, to: 1799001800 }), name);
    const lines = text.split('\r\n'), long = lines.filter((l) => Buffer.byteLength(l) > 75), whole = text.replace(/\r\n /g, '').split('\r\n').find((l) => l.startsWith('SUMMARY:')).slice(8).replace(/\\(.)/g, '$1');
    return (long.length || /[\uD800-\uDBFF]$/m.test(text) || /[\r\n]/.test(lines.join('')) || lines.pop() !== '' || whole !== name) && `${long.length} lines are too long, and the name came back as ${whole}`;
  }],
  ['Shift and an arrow seek from the dial, and End is the end of the scale', ['desk'], async ({ page }) => {
    const next = await page.evaluate(() => { const { STATIONS, R } = window.SKY; return Math.min(...STATIONS.filter((S) => S.band === R.band && S.f > R.f[R.band]).map((S) => S.f)); });
    await page.focus('#tuneDial'); await page.keyboard.press('Shift+ArrowRight');
    const sought = await until(async () => await freq(page) === next, 2500); await page.keyboard.press('End'); await sleep(200);
    return (!sought || await freq(page) !== 1700 || await scrolled(page) > 0) && `sought ${sought ? 'well' : 'elsewhere than ' + next}, then End went to ${await freq(page)}, scrolled ${await scrolled(page)} px`;
  }],

  // The time at the top has seconds (the owner, 1 January 2027), and goes by the clock the programs go by: looked at in the
  // middle of three seconds in a row.
  ['the time at the top is right to the second', ['desk'], async ({ page }) => {
    const seen = await page.evaluate(async () => {
      const { clock } = window.SKY, out = [], now = () => Date.now() + clock.off + clock.shift;
      for (let i = 0; i < 3; i++) { await new Promise((r) => setTimeout(r, 1500 - now() % 1000)); out.push([document.querySelector('#clock').textContent, new Date(now()).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit', second: '2-digit' })]); }
      return out;
    });
    return seen.some(([says, is]) => says !== is) && seen.map(([says, is]) => `${says} at ${is}`).join('; ');
  }],

  // The site's own pages leave the radio playing, and their way back leads to it.
  ['a page opened while the radio plays takes a tab of its own, and leads back to it', ['desk'], async ({ ctx, page }) => {
    await page.evaluate(() => { window.__same = true; });
    const still = () => page.evaluate(() => window.__same && window.SKY.R.on);
    const [apart] = await Promise.all([ctx.waitForEvent('page'), page.click('footer .pages a[href="about"]')]); await apart.waitForLoadState();
    if (!/\/about$/.test(apart.url()) || !await still()) return `About opened at ${apart.url()}, the radio ${await still() ? 'on' : 'gone'}`;
    await apart.click('nav a[href="updates"]'); await apart.waitForURL(/\/updates$/); await apart.click('nav li:first-child a');
    if (!await until(async () => await still() && !await scrolled(page), 4000) || ctx.pages().length !== 2) return `Radio didn't go back to the one playing (${ctx.pages().length} tabs)`;
    // A ticket at the end of a new station's post (tools/site_pages.py), which waits for its day, is brought out here for Laugh Line
    await apart.evaluate(() => { const a = document.querySelector('.tune'); a.closest('article').hidden = false; a.setAttribute('href', './#1240'); }); await apart.click('.tune');
    if (!await until(async () => await still() && await freq(page) === 1240, 4000) || ctx.pages().length !== 2) return `a ticket on Updates left the one playing at ${await freq(page)} (${ctx.pages().length} tabs)`;
    await apart.click('nav a[href="about"]'); await apart.waitForURL(/\/about$/); await apart.click('main a[href="./#dial"]');
    return !await until(async () => await still() && Math.abs((await boxOf(page, '#dial')).y) < 60, 4000) && `About's link to the stations left On the dial ${Math.round((await boxOf(page, '#dial')).y)} px off`;
  }],
  ["on Stations, a station's poster and its Tune in each take the playing radio there", ['desk'], async ({ ctx, page }) => {
    await page.evaluate(() => { window.__same = true; });
    const [apart] = await Promise.all([ctx.waitForEvent('page'), page.click('.parts a[href="stations"]')]); await apart.waitForLoadState();
    const went = [];
    for (const [way, f] of [['[data-key="laugh"] .to', 1240], ['[data-key="nocturne"] .rp', 89.5]]) { await apart.click(way); went.push(await until(async () => await freq(page) === f && await page.evaluate(() => window.__same && window.SKY.R.on), 4000)); }
    return !(went.every(Boolean) && ctx.pages().length === 2) && `it went ${went.map((x) => (x ? 'there' : 'elsewhere')).join(', then ')}, and is at ${await freq(page)} (${ctx.pages().length} tabs)`;
  }],
  // One listed before it's on the air (ON_AIR, in tools/site_pages.py): its day is made up here, so there's always one to try.
  ["on Stations, a new station's day gives way to Tune in at its first moment", ['desk'], async ({ ctx, base }) => {
    const at = Date.parse('2027-05-03T04:00Z'), built = fs.readFileSync(path.join(root, 'stations.html'), 'utf8'), seen = [];
    const way = '<a class="to" target="radio" href="./#640"', made = built.replace(way + '>', `<p class="from" data-from="${at / 1000}">On the air from May 3, 2027</p>${way} hidden>`);
    for (const ms of [at - 1000, at]) {
      const p = await ctx.newPage(); await p.clock.setFixedTime(new Date(ms)); await p.route('**/stations', (r) => r.fulfill({ contentType: 'text/html; charset=utf-8', body: made })); await p.goto(base + 'stations');
      seen.push(await p.evaluate(() => [...document.querySelectorAll('[data-key="whodunit"] :is(.from, .to)')].filter((x) => x.checkVisibility()).map((x) => x.className).join())); await p.close();
    }
    return seen.join() !== 'from,to' && `a second before it shows “${seen[0]}”, and at it “${seen[1]}”`;
  }],
  ['with the radio off, a page opens in the same tab, and so does the way back', ['desk'], async ({ ctx, page }) => {
    await page.evaluate(() => window.SKY.power(false)); await page.click('footer .pages a[href="stations"]'); await page.waitForURL(/\/stations$/);
    await page.click('.home'); await page.waitForFunction(() => window.SKY);
    return ctx.pages().length > 1 && `${ctx.pages().length} tabs`;
  }],
  ...[['phone', 'sleeph'], ['tablet', 'log'], ['desk', 'how'], ['desk', 'dial']].map(([screen, id]) => [`a link to #${id} lands on it`, [screen], async ({ page, base }) => {
    await page.goto('about:blank'); await page.goto(base + '#' + id); await page.waitForFunction(() => window.SKY);
    const at = async () => (await boxOf(page, '#' + id)).y; let y0 = 1e9;
    for (let i = 0, y; i < 12 && (y = await at()) !== y0; i++) { y0 = y; await sleep(500); } // until the page has settled round it
    const end = await page.evaluate(() => scrollY + innerHeight > document.documentElement.scrollHeight - 2); // How it works and the foot of the page are shorter than a computer's window, which can't go further down
    return (y0 < -5 || y0 > (end ? 200 : 60)) && `${Math.round(y0)} px from the top`;
  }]),
  // On a slow line the radio starts with the stations whose records are in, and the others come on the wall above the log as
  // theirs arrive (src/page/02-weeks.js, holdStill). Here all but four wait until the page has landed, in a browser that
  // doesn't hold a page still by itself: Chrome does, most of the time.
  ['a link to #log stays on it while stations come on the wall above', ['phone', 'tablet', 'desk'], async ({ ctx, page, base }) => {
    let asked = 0, letIn; const landed = new Promise((ok) => { letIn = ok; });
    await ctx.route(/\/(parts|jukebox)\//, async (r) => { if (asked++ >= 4) await landed; await r.continue(); });
    await page.goto('about:blank'); await page.goto(base + '#log');
    if (!await until(() => page.evaluate(() => !!window.SKY), 10000)) return "the radio doesn't start with four stations' records in";
    const see = async () => [await page.evaluate(() => document.querySelectorAll('#rows .row').length), Math.round((await boxOf(page, '#log')).y)];
    await page.evaluate(() => { for (const e of [document.documentElement, document.body]) e.style.overflowAnchor = 'none'; });
    const [few, y0] = await see(); letIn();
    await until(async () => (await see())[0] > few + 4, 6000); let seen = [];
    for (let i = 0, now; i < 12 && String(now = await see()) !== String(seen); i++) { seen = now; await sleep(500); }
    if (seen[0] <= few + 4) return `only ${seen[0]} stations on the wall, ${few} of them from the start`;
    return (seen[1] < -5 || seen[1] > 60) && `${y0} px from the top with ${few} stations on the wall, ${seen[1]} px with ${seen[0]}`;
  }],
  ['an old link to the privacy policy, #legal, goes to its page', ['desk'], async ({ page, base }) => {
    await page.goto('about:blank'); await page.goto(base + '#legal');
    return !await until(() => page.url() === base + 'privacy', 5000) && page.url();
  }],
  // A station's address, needleanddial.com/640, opens the radio with the needle there, and leaves nothing in the address
  // that would put it back there later (src/page/03-dial-memory.js).
  ["a station's address opens the radio on it, off, saying how to hear it, and the dial is the listener's from then on", ['phone', 'desk'], async ({ ctx, page, base }) => {
    const says = async (what) => until(async () => (await own.evaluate(() => document.querySelector('#card .ptitle').textContent)) === what, 2000);
    await page.close(); const own = await ctx.newPage(), at = () => own.evaluate(() => [window.SKY.R.band, Math.round(window.SKY.R.f[window.SKY.R.band] * 10) / 10, window.SKY.R.on, location.href]).then(String);
    for (const [there, want] of [['93.3', 'FM,93.3'], ['1240/', 'AM,1240'], ['6925', 'SW,6925'], ['#640', 'AM,640']]) {
      await own.goto('about:blank'); await own.goto(base + there); await own.waitForURL(base); await own.waitForFunction(() => window.SKY && document.querySelector('#needle').style.left);
      if (await at() !== `${want},false,${base}`) return `${there} opened on ${await at()}`;
      const hear = { FM: '93.3 FM', AM: `${want.slice(3)} AM`, SW: '6.925 MHz' }[want.slice(0, 2)];
      if (!await says(`Press power to hear ${hear}.`)) return `${there}: the card doesn't say how to hear ${hear}`;
    }
    await own.evaluate(() => window.SKY.sweepTo('AM', 1070, 1)); await until(async () => /^AM,1070,/.test(await at())); if (!await says('Press power to warm up the tubes.')) return 'the needle moved off, and the card still says how to hear the station the link named';
    await sleep(100); await own.reload(); await own.waitForFunction(() => window.SKY);
    return await at() !== `AM,1070,false,${base}` && `moved to 1070 and loaded again, it was on ${await at()}`;
  }],
  ["a link to a station tunes a radio that's open, and it plays on; a number with no station on it changes nothing", ['desk'], async ({ page, base }) => {
    await page.evaluate(() => { window.__same = true; location.hash = '#1240'; });
    if (!await until(async () => await tuned(page) === 'WHAH', 4000)) return `#1240 left it on ${await freq(page)}`;
    await page.evaluate(() => { location.hash = '#1234'; }); await sleep(900);
    const [on, url] = await page.evaluate(() => [window.__same && window.SKY.R.on, location.href]);
    return (!on || await freq(page) !== 1240 || url !== base) && `#1234: the radio ${on ? 'on' : 'off'}, on ${await freq(page)}, at ${url}`;
  }],
  ['a page loaded again stays where it was', ['desk'], async ({ page }) => {
    await page.evaluate(() => scrollTo({ top: 900, behavior: 'instant' })); await sleep(300); await page.reload(); await page.waitForFunction(() => window.SKY);
    return !await until(async () => Math.abs(await scrolled(page) - 900) < 80, 3000) && `at ${await scrolled(page)} px`;
  }],
  ["an address the site doesn't have, however deep, gets a page that leads back", ['desk'], async ({ page, base, errors }) => {
    await page.goto(base + 'old/show/page.html'); await page.evaluate(() => document.fonts.ready); errors.length = 0; // the page's own 404
    const [type, back] = await page.evaluate(() => [document.fonts.check('900 40px Archivo'), document.querySelector('.home').href]);
    return (!type || back.replace(/#.*/, '') !== base) && `its typeface ${type ? 'came' : "didn't come"}, and its way back is ${back}`;
  }],

  // The first screen: what has to be on it at each size of window, and nothing past its right edge.
  ...[['phone', [[390, 844], [360, 740], [393, 692], [360, 640]], '#presets'], ['phone', [[844, 390], [932, 430], [667, 375]], '.c-pow, #card, .c-tune'],
    ['desk', [[1440, 900], [1366, 657], [1920, 1080]], '#presets, .parts a']].map(([screen, sizes, what]) => [`${what} on the first screen at ${sizes.map((s) => s.join(' by ')).join(', ')}`, [screen], async ({ page }) => {
    const wrong = [];
    for (const [width, height] of sizes) {
      await page.setViewportSize({ width, height }); await sleep(400);
      const [low, over] = await page.evaluate((s) => [Math.max(...[...document.querySelectorAll(s)].map((e) => e.getBoundingClientRect().bottom)), document.documentElement.scrollWidth - innerWidth], what);
      if (low > height + 1.5 || over > 0) wrong.push(`at ${width} by ${height} they end at ${Math.round(low)} px${over > 0 ? `, and the page is ${over} px too wide` : ''}`);
    }
    return wrong.join('; ');
  }]),
  // The sleep timer was at the foot of the page, "inconvenient to access" (the owner, 2 January 2027). It's the first thing
  // under the radio, its switch as wide as the presets above it, and a window with a tall poster has room for it by that.
  ...[['phone', [[390, 844], [360, 740], [320, 568], [844, 390]]], ['desk', [[1440, 900], [1239, 800], [1080, 740], [1079, 900], [960, 950], [600, 900], [1080, 1400], [1850, 1980], [600, 1400], [1065, 1800]]]].map(([screen, sizes]) => ['the sleep timer is right under the radio, whatever the window', [screen], async ({ page }) => {
    const wrong = [];
    for (const [width, height] of sizes) {
      await page.setViewportSize({ width, height }); await sleep(300);
      const bad = await page.evaluate(() => {
        scrollTo(0, 0); const box = (s) => document.querySelector(s).getBoundingClientRect(), timer = box('#sleep'), set = box('#sleepSet'), keys = box('#presets'), down = timer.top - box('.radio').bottom;
        const cut = [...document.querySelectorAll('#sleepSet button')].filter((b) => { const g = document.createRange(); g.selectNodeContents(b); const t = g.getBoundingClientRect(), e = b.getBoundingClientRect(); return e.height < 44 || t.height > 24 || t.left < e.left || t.right > e.right; });
        return [(down < 8 || down > 40) && `${Math.round(down)} px under the radio`, cut.length && `“${cut.map((b) => b.textContent).join('”, “')}” don't fit`,
          innerWidth > 599 && innerHeight > 500 && Math.max(Math.abs(set.left - keys.left), Math.abs(set.right - keys.right)) > 1.5 && "its switch isn't under the presets", innerHeight > 1399 && timer.bottom > innerHeight && 'not on the first screen'].filter(Boolean).join(', ');
      });
      if (bad) wrong.push(`at ${width} by ${height}: ${bad}`);
    }
    return wrong.join('; ');
  }]),
  ['How it works leads to the sleep timer, and the next Tab is on its switch', ['phone', 'desk'], async ({ page }) => {
    await page.click('#how a[href="#sleep"]');
    const seen = await until(() => page.evaluate(() => { const r = document.querySelector('#sleepSet').getBoundingClientRect(); return r.top > 0 && r.bottom < innerHeight; }), 3000); await page.keyboard.press('Tab');
    return (!seen || !await page.evaluate(() => document.activeElement.dataset.sleep === 'night')) && `its switch ${seen ? 'in' : 'not in'} the window, and Tab went to ${await page.evaluate(() => document.activeElement.outerHTML.slice(0, 60))}`;
  }],
  // On the poster the words, the call letters and the building each have a place of their own. In December 2026 a window
  // half a computer's screen wide had the frequency printed over the call letters, or the letters up against the line about
  // the site, and the building no bigger than a stamp's. (On a phone they share: the building stands behind the words.)
  ["every station's words, call letters and building keep clear of each other on the poster, whatever the window", ['desk'], async ({ page }) => {
    const wrong = [];
    for (const [width, height] of [[600, 501], [683, 641], [768, 740], [1024, 698], [600, 900], [768, 954], [864, 920], [960, 911], [960, 950], [1079, 1049], [600, 1100], [820, 1180], [1024, 1292], [1080, 740], [1080, 1399], [1080, 1400], [1850, 1980], [600, 1400], [1065, 1800]]) {
      await page.setViewportSize({ width, height });
      wrong.push(...await page.evaluate(async () => {
        const { STATIONS, R, holds, sweepTo } = window.SKY, bad = [], frame = () => new Promise((r) => requestAnimationFrame(r)), box = (s) => document.querySelector(s).getBoundingClientRect();
        const lines = (s) => { const g = document.createRange(); g.selectNodeContents(document.querySelector(s)); return [...g.getClientRects()].filter((r) => r.width > 1); };
        const meet = (a, b, gap) => a.left < b.right + gap && b.left < a.right + gap && a.top < b.bottom + gap && b.top < a.bottom + gap;
        for (const S of STATIONS.filter((x) => holds(x, Date.now() / 1000))) {
          sweepTo(S.band, S.f, 1); for (let n = 0; n < 90 && (R.band !== S.band || Math.abs(R.f[S.band] - S.f) > 1e-6); n++) await frame();
          // The letters stand on the foot of their room, as large as it lets them; the building's box has air of its own.
          const call = new Image(); call.src = `posters/${S.key}-call.svg`; await call.decode();
          const tall = call.naturalHeight / call.naturalWidth, room = box('#room'), w = Math.min(room.width, room.height / tall), art = box('#art'), side = Math.min(art.width, art.height);
          const parts = [['the line about the site', [...lines('header.top .sub'), ...lines('header.top .clock')], 3], ['the call letters', [new DOMRect(room.left, room.bottom - w * tall, w, w * tall)], 3], ['the frequency and the name', lines('#num'), 3], ['the building', [art], 0]];
          const out = parts.flatMap(([a, A, p], i) => parts.slice(i + 1).filter(([, B, q]) => A.some((x) => B.some((y) => meet(x, y, Math.min(p, q))))).map(([b]) => `${a} on ${b}`));
          if (!document.querySelector('#num i')) out.push('no name under its call letters'); if (side < box('#poster').height * .3) out.push(`a building ${Math.round(side)} px tall`);
          if (out.length) bad.push(`${S.key} at ${innerWidth} by ${innerHeight}: ${out.join(', ')}`);
        }
        return bad;
      }));
    }
    return wrong.slice(0, 5).join('; ') + (wrong.length > 5 ? `; and ${wrong.length - 5} more` : '');
  }],
  // The ticket is one height whatever it says, and no line on it is cut through: each is all there, or not there.
  ['every station fits the ticket, no line cut through', ['phone', 'desk'], async ({ page }) => {
    const tall = new Set(), wrong = [];
    for (const key of await page.evaluate(() => window.SKY.STATIONS.filter((S) => window.SKY.holds(S, Date.now() / 1000)).map((S) => S.key))) {
      await page.evaluate((k) => { const S = window.SKY.STATIONS.find((x) => x.key === k); window.SKY.sweepTo(S.band, S.f, 1); }, key);
      if (!await until(() => page.evaluate((k) => window.SKY.TUNED && window.SKY.TUNED.key === k && document.querySelector('#card').dataset.state === 'tuned', key), 3000)) { wrong.push(`${key} didn't come in`); continue; }
      const look = () => page.evaluate(() => {
        const card = document.querySelector('#card'), c = card.getBoundingClientRect(), bad = [];
        const w = document.createTreeWalker(card, NodeFilter.SHOW_TEXT), range = document.createRange();
        for (let t; (t = w.nextNode());) {
          if (!t.data.trim() || t.parentElement.closest('.sr') || !t.parentElement.getClientRects().length) continue;
          range.selectNodeContents(t);
          // What shows of a line is what's inside the ticket and every box that clips it on the way there.
          const boxes = [c]; for (let e = t.parentElement; e !== card; e = e.parentElement) if (getComputedStyle(e).overflowY !== 'visible') boxes.push(e.getBoundingClientRect());
          for (const r of range.getClientRects()) { const top = Math.max(r.top, ...boxes.map((b) => b.top)), low = Math.min(r.bottom, ...boxes.map((b) => b.bottom)); if (low - top > 3 && low - top < r.height - 4) bad.push(t.data.trim().slice(0, 40)); }
        }
        return [Math.round(c.height), bad];
      });
      for (const side of ['', "'s back"]) { // and what just played, on its back
        const [height, cut] = await look(); await page.evaluate(() => document.querySelector('#turn').click());
        tall.add(height); if (cut.length) wrong.push(`${key}${side}: ${cut.join(', ')}`);
      }
    }
    if (tall.size > 1) wrong.push(`the ticket was ${[...tall].join(', ')} px tall`);
    return wrong.join('; ');
  }],
  ['Just played turns the ticket over to the last things on the station, and On now turns it back', ['phone', 'desk'], async ({ page, hand }) => {
    const look = () => page.evaluate(() => { const q = (s) => document.querySelector('#card ' + s), c = document.querySelector('#card'); return { h: Math.round(c.getBoundingClientRect().height), title: q('.ptitle') && q('.ptitle').textContent, turn: q('#turn') && q('#turn').textContent,
      rows: [...c.querySelectorAll('.played a')].map((a) => ({ to: a.href, new: a.target, says: a.textContent, title: a.title })), held: document.activeElement.id, said: document.querySelector('#say') ? document.querySelector('#say').textContent : '' }; });
    const turn = async () => { const b = await boxOf(page, '#turn'); await press(hand, b.cx, b.cy); await sleep(150); }, wrong = [], on = await look();
    await turn(); const back = await look();
    if (back.turn !== 'On now' || back.title || !back.rows.length || back.rows.length > 3 || back.h !== on.h) wrong.push(`turned, it has ${JSON.stringify(back)}`);
    if (back.rows.some((r) => !r.to.startsWith('https://archive.org/details/') || r.new !== '_blank' || !r.says.startsWith(r.title) || !/\d:\d\d [AP]M/.test(r.says))) wrong.push(`its rows are ${JSON.stringify(back.rows)}`);
    await turn(); const face = await look(); if (face.title !== on.title || face.rows.length || face.turn !== 'Just played') wrong.push(`turned back, it has ${JSON.stringify(face)}`);
    // By the keyboard, which keeps its place as the words under it change; then another station's ticket, and the radio off and on, face up.
    await page.focus('#turn'); await page.keyboard.press('Enter'); await sleep(150); if ((await look()).held !== 'turn' || !(await look()).rows.length) wrong.push(`by the keyboard: ${JSON.stringify(await look())}`);
    const to = (key) => page.evaluate((k) => { const S = window.SKY.STATIONS.find((x) => x.key === k); window.SKY.sweepTo(S.band, S.f, 1); }, key), up = () => until(async () => { const l = await look(); return l.turn === 'Just played' && !l.rows.length; }, 5000);
    await to('gramophone'); if (!await up()) wrong.push('another station came in on its back');
    await page.click('#turn'); await page.evaluate(() => { window.SKY.power(false); window.SKY.power(true); }); if (!await up()) wrong.push('the radio came on with its ticket on its back');
    return wrong.join('; ');
  }],
  // What it lists, against the whole week's list read from its start: a show that stops for breaks once, from when it began, and
  // never what's on now, a commercial, a newscast or a station break.
  ["what Just played lists is what the schedule had on, on every station", ['desk'], async ({ page }) => page.evaluate(() => {
    const { SCH, STATIONS, holds, describe, justPlayed, clock } = window.SKY, { week, base } = SCH.at(STATIONS[0], (Date.now() + clock.off) / 1000), bad = [];
    for (const T of STATIONS) {
      const list = []; // everything heard at its place on the dial, each with its title, when it began, and its pieces, cut off where 840 changes hands
      for (const [S, g] of STATIONS.filter((S) => S.band === T.band && S.f === T.f).flatMap((S) => SCH.forWeek(S, week).map((g) => [S, g]))) {
        let a = base + g.s, b = a + g.d; const from = holds(S, a + 0.5), to = holds(S, b - 0.5); if (!g.f || ['ad', 'psa', 'news'].includes(g.k) || (!from && !to)) continue;
        if (from !== to) { let lo = a, hi = b; while (hi - lo > 0.1) { const m = (lo + hi) / 2; if (holds(S, m) === to) hi = m; else lo = m; } if (to) a = Math.round(hi); else b = Math.round(hi); }
        list.push({ title: describe(S, g).title, at: Math.max(a, base + g.s + (g.lead || 0)), goesOn: g.pi > 0, pieces: [[a, b]] });
      }
      list.sort((x, y) => x.pieces[0][0] - y.pieces[0][0]);
      for (let i = list.length - 1; i > 0; i--) if (list[i].goesOn && list[i - 1].title === list[i].title) list[i - 1].pieces.push(...list.splice(i, 1)[0].pieces);
      for (let i = 1; i < 60 && bad.length < 5; i++) {
        const t = base + i * 9973; if (!holds(T, t)) continue;
        const want = list.filter((x) => x.pieces[0][0] <= t && !x.pieces.some(([a, b]) => a <= t && t < b)).slice(-3).reverse().map((x) => `${Math.round(x.at - base)} ${x.title}`).join('; ');
        const got = justPlayed(T, t, 3).map((x) => `${Math.round(x.at - base)} ${x.d.title}`).join('; ');
        if (got !== want) bad.push(`${T.key} at ${Math.round(t - base)} s into the week: ${got}, not ${want}`);
      }
    }
    return bad.join(' | ');
  })],
  ["Share on the ticket sends the station's own address, which opens the radio there", ['phone', 'desk'], async ({ ctx, page, base }) => {
    await page.evaluate(() => { const sent = (window.SENT = []); navigator.share = async (x) => { sent.push(x.url, x.text); }; navigator.clipboard.writeText = async (x) => { sent.push(x); }; });
    await page.click('#share'); await sleep(150);
    const [[url, text], says] = await page.evaluate(() => [window.SENT, document.querySelector('#share').textContent]), phone = text !== undefined;
    if (url !== `${base}900` || (phone ? text !== 'Rocket 900 on Needle & Dial' : says !== 'Copied')) return `it sent ${url}, ${text}, and says ${says}`;
    if (!await until(() => page.evaluate(() => document.querySelector('#share').textContent === 'Share'), 4000)) return 'it never says Share again';
    const friend = await ctx.newPage(); await friend.goto(url); await friend.waitForFunction(() => window.SKY); const at = await until(async () => await freq(friend) === 900, 4000);
    return !at && `the friend's radio is at ${await freq(friend)}`;
  }],
  // An emergency alert's title says what it is and of what year, so all of it shows. The titles are the copy's, a year of them.
  ["no emergency alert's title is cut short on a computer's ticket", ['desk'], async ({ page }) => {
    const copy = path.join(__dirname, '..', 'alerts'), titles = (fs.existsSync(copy) ? fs.readdirSync(copy) : []).flatMap((f) => [...fs.readFileSync(path.join(copy, f), 'utf8').matchAll(/^title: (.+)$/gm)].map((m) => m[1]));
    await page.setViewportSize({ width: 1280, height: 800 }); await sleep(300);
    return page.evaluate((all) => { const t = document.querySelector('#card .ptitle'); return all.filter((x) => { t.textContent = x; return t.scrollHeight > t.clientHeight + 2; }).join('; '); }, titles);
  }],
];

(async () => {
  const words = process.argv.slice(2).join(' ').toLowerCase();
  const server = http.createServer(pages(root)).listen(0);
  const base = `http://localhost:${server.address().port}/`;
  const browser = noPopups(await pw.chromium.launch({ executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome', args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] }));
  const runs = CHECKS.flatMap(([name, screens, go]) => screens.map((screen) => ({ name: `${screen}: ${name}`, screen, go }))).filter((r) => r.name.toLowerCase().includes(words));
  const one = async ({ screen, go }) => {
    const [width, height] = SCREENS[screen], finger = screen !== 'desk', errors = [];
    const ctx = await browser.newContext({ viewport: { width, height }, isMobile: finger, hasTouch: finger });
    try {
      await ctx.route(/archive\.org\/metadata/, (r) => r.fulfill({ status: 200, body: '{}' }));
      await ctx.route(/archive\.org\/download/, (r) => r.fulfill({ status: 200, contentType: 'audio/wav', body: SILENCE }));
      const page = await ctx.newPage(); page.on('pageerror', (e) => errors.push(String(e))); page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
      await page.goto(base); await page.waitForFunction(() => window.SKY); await page.evaluate(() => document.fonts.ready);
      await page.evaluate(() => { window.SKY.power(true); const S = window.SKY.STATIONS.find((x) => x.key === 'rocket'); window.SKY.sweepTo(S.band, S.f, 1); });
      await until(() => page.evaluate(() => window.SKY.TUNED && window.SKY.TUNED.key === 'rocket' && document.querySelector('#card').dataset.state === 'tuned'), 5000);
      return await go({ ctx, page, base, errors, wide: width, hand: await handOn(ctx, page, finger) }) || errors.join(' | ');
    } catch (e) { return String(e).split('\n')[0]; } finally { await ctx.close(); }
  };
  // Three at a time, each in a browser context of its own; printed in order.
  let next = 0;
  await Promise.all([0, 1, 2].map(async () => { while (next < runs.length) { const r = runs[next++]; r.wrong = await one(r); } }));
  await browser.close(); server.close();
  for (const r of runs) console.log(`${r.wrong ? 'FAIL' : 'PASS'}  ${r.name}${r.wrong ? `\n      ${r.wrong}` : ''}`);
  const failed = runs.filter((r) => r.wrong).length;
  console.log(failed ? `${failed} of ${runs.length} checks of the controls failed` : `all ${runs.length} checks of the controls passed`);
  process.exitCode = failed || !runs.length ? 1 : 0;
})();
