// SPDX-License-Identifier: MPL-2.0
// The pop-ups that say what's new (src/page/19-popup.js), on the built page in headless Chrome, with made-up ones in
// place of its own: that one is over the page for whoever opens it once it's due, and comes up by itself on a page
// that's open already, but not for anyone new to the site; that it waits for its stations, for a hand on the radio, for a
// tab that's out of sight and for a page that lies over the radio; that every way of closing it closes it for good, and
// the end of its day too; that the radio plays on under it; and that one only a newer build has offers to load that
// build. Then that they fit, on nine screens: these, and the page's own, whose words in src/updates.json are for a phone
// too.
//
//   node tools/test_popups.js [words]     (only the checks whose names hold the words; build first with tools/build.py)
//
// Archive audio is answered with silence, so it runs offline. Needs Chrome (CHROME_PATH, or /usr/bin/google-chrome),
// playwright-core and axe-core. It prints each check and exits 1 if any fails. ND_BROWSER=firefox or webkit runs it in
// Playwright's own build of that engine, as it does tools/test_playback.js (.github/workflows/playback-firefox.yml
// and playback-mac.yml, every night): WebKit drew the box as tall as the window, its words at the top and its way out at the foot, where Chrome
// had it right (28 Dec 2026).
const fs = require('fs');
const http = require('http');
const path = require('path');
let pw;
try { pw = require('playwright-core'); } catch (e) { pw = require('playwright'); }
const { pages } = require('./serve.js');

const ENGINE = (process.env.ND_BROWSER || 'chromium').toLowerCase();
if (!['chromium', 'firefox', 'webkit'].includes(ENGINE)) throw new Error(`ND_BROWSER=${ENGINE}: chromium, firefox or webkit`);
const root = path.join(__dirname, '..', 'dist');
const AXE = fs.readFileSync(path.join(path.dirname(require.resolve('axe-core/package.json')), 'axe.min.js'), 'utf8');
const SCREENS = [[375, 553], [360, 640], [390, 664], [844, 390], [700, 560], [683, 640], [768, 1024], [1280, 720], [1440, 900]]; // the first is an iPhone SE's, with Safari's bars; 683 by 640 is half of a small laptop's
const HTML = fs.readFileSync(path.join(root, 'index.html'), 'utf8'), [BLOCK, OWN] = /<script id="popups" type="application\/json">([^]*?)<\/script>/.exec(HTML);
const [LIST, FILES] = /<script id="catalog" type="application\/json">([^]*?)<\/script>/.exec(HTML), WEEK = JSON.parse(FILES)[0]; // the page's weeks: a file each
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function until(ask, ms = 8000) { const t = Date.now(); for (;;) { const v = await ask(); if (v || Date.now() - t > ms) return v; await sleep(50); } }
const SILENCE = (() => { const sr = 8000, n = sr * 60, b = Buffer.alloc(44 + n * 2); b.write('RIFF', 0); b.writeUInt32LE(36 + n * 2, 4); b.write('WAVEfmt ', 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22); b.writeUInt32LE(sr, 24); b.writeUInt32LE(sr * 2, 28); b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write('data', 36); b.writeUInt32LE(n * 2, 40); return b; })();

// A made-up announcement, live from so many seconds from now, for a day.
const DAY = 86400, pop = (id, stations, from = -60, more = {}) => { const at = Date.now() / 1000 + from; return { id, at, until: at + DAY, title: `The news of ${id}`, text: `What there is to say about ${id}.`, stations, ...more }; };
const came = (hours) => ({ 'needle-dial.came': String(Math.floor(Date.now() / 1000 - hours * 3600)) }); // what the browser of somebody who first came so many hours ago has
// What's in the box: whether it's up and over the page, its titles and words, the posters in it and the presses under them,
// what a screen reader calls it, where the keyboard is, and whether the page under it is held still.
const box = (page) => page.evaluate(() => {
  const b = document.querySelector('#pop'), all = (s) => [...b.querySelectorAll(s)], said = (a) => (b.getAttribute(a) || '').split(' ').map((id) => (document.getElementById(id) || { textContent: '' }).textContent).join(' ');
  return !b.open ? { up: false } : { up: true, over: b.matches(':modal'), titles: all('h2').map((x) => x.textContent), words: all('section p:first-of-type').map((x) => x.textContent), posters: all('.rp').map((x) => x.dataset.key), stamps: all('.presets button').map((x) => x.textContent), tunes: all('[data-tune]').length, named: said('aria-labelledby'), told: said('aria-describedby'), at: document.activeElement.id, held: document.documentElement.classList.contains('under') };
});
const isUp = async (page) => (await box(page)).up, comes = (page, ms) => until(() => isUp(page), ms), goes = (page) => until(async () => !(await isUp(page)), 2000);
const differs = (got, want) => Object.entries(want).filter(([k, v]) => JSON.stringify(got[k]) !== JSON.stringify(v)).map(([k, v]) => `${k} is ${JSON.stringify(got[k])}, not ${JSON.stringify(v)}`).join('; ');
const radio = (page) => page.evaluate(() => { const { R, TUNED, A } = window.SKY; return { on: R.on, band: R.band, f: R.f[R.band], tuned: TUNED ? TUNED.key : '', plays: !!A.el && !A.el.paused }; });
const play = async (page, key = 'rocket') => { await page.evaluate((k) => { const S = window.SKY.STATIONS.find((x) => x.key === k); window.SKY.power(true); window.SKY.sweepTo(S.band, S.f, 1); }, key); return until(async () => { const r = await radio(page); return r.tuned === key && r.plays; }); };
const ask = (page) => page.evaluate(() => document.dispatchEvent(new Event('visibilitychange'))); // as a tab brought back does: the page looks for a newer build, and for a pop-up
const meant = (page) => page.evaluate(() => new Promise((r) => { requestAnimationFrame(() => setTimeout(r)); })).then(() => sleep(700)); // a press in a pop-up's first moment, once it's drawn, isn't for it
// A page that's open and set up two seconds or more before its pop-up's minute, or before the end of its pop-up's day. A
// slow machine is given twice as long, and twice again, until it is: GitHub's Mac took more than five seconds to open one
// (28 Dec 2026), and it was up already.
const early = async (v, station, set, end = false) => {
  for (let s = 5; s < 200; s *= 2) {
    const news = pop('a', [station], end ? s - DAY : s), then = end ? news.until : news.at, page = await v.visit([news]), was = await set(page);
    if (Date.now() / 1000 < then - 2) return { page, was, until: (more) => (then + more) * 1000 - Date.now() };
    await page.close();
  }
  throw new Error("the page never opened before its pop-up's minute");
};
const CUT_OFF = /Fetch API cannot load \S+ due to access control checks/; // how WebKit puts a request of the page's that a reload cut off, though the page caught it

// ---- The checks: a name, and what it does as a visitor (visit, below). It returns what's wrong, or nothing.
const CHECKS = [
  ["one that's due is over the page as it opens; one that's early or past, or whose stations aren't all on the dial, isn't", async (v) => {
    const page = await v.visit([pop('due', ['rocket']), pop('early', ['rocket'], 3600), pop('past', ['rocket'], -DAY - 60), pop('waiting', ['rocket', 'nowhere'])]);
    await comes(page);
    return differs(await box(page), { up: true, over: true, titles: ['The news of due'], words: ['What there is to say about due.'], posters: ['rocket'], tunes: 1, named: 'The news of due', told: 'What there is to say about due.', at: 'pop-h0', held: true });
  }],
  // The browser says the box has closed with its next frame, and a link's page may open before that (once in CI, 28 Dec
  // 2026). So on the way to Updates it never says so here.
  ['however it is closed, it never comes back; a press on its words, or a drag that ends beside it, leaves it up', async (v) => {
    const wrong = [], page = await v.visit([pop('a', ['rocket'])]);
    const ways = { Close: () => page.click('#popShut'), Escape: () => page.keyboard.press('Escape'), 'a press beside it': () => page.mouse.click(8, 8), 'Tune in': () => page.click('.pop-tune'), 'More in Updates': async () => { await page.evaluate(() => addEventListener('close', (e) => e.stopImmediatePropagation(), true)); await page.click('.pop-foot a'); await page.waitForURL(/\/updates#past$/); } };
    for (const [way, close] of Object.entries(ways)) {
      if (!await comes(page)) { wrong.push(`not there to close by ${way}`); break; }
      await meant(page);
      if (way === 'Close') {
        const h = await page.locator('#pop-h0').boundingBox();
        await page.mouse.click(h.x + 5, h.y + 5); await page.mouse.down(); await page.mouse.move(8, 8); await page.mouse.up(); await sleep(100);
        if (!await isUp(page)) { wrong.push('closed by a press on its words, or a drag'); await v.again(page); await comes(page); await meant(page); }
      }
      await close();
      if (way !== 'More in Updates' && !await goes(page)) wrong.push(`${way} left it up`);
      await v.again(page); await sleep(600);
      if (await isUp(page)) wrong.push(`back after ${way}`);
      await page.evaluate(() => localStorage.clear()); await v.again(page);
    }
    return wrong.join('; ');
  }],
  ['left up, it is there at the next visit; closed in one tab, it closes in the other', async (v) => {
    const page = await v.visit([pop('a', ['rocket'])]);
    await comes(page); await v.again(page);
    if (!await comes(page)) return 'gone at the next visit, though nobody closed it';
    const other = await v.tab(); if (!await comes(other)) return 'not in the second tab';
    await meant(other); await other.click('#popShut');
    return !await goes(page) && 'still up in the first tab';
  }],
  ["its day over, one left up goes by itself, but not from under whoever is reading it, and isn't there at the next visit", async (v) => {
    const minute = (page) => page.evaluate(() => { const now = performance.now.bind(performance); performance.now = () => now() + 61000; }); // the page's own clock, a minute on
    const { page, was, until: left } = await early(v, 'rocket', async (page) => {
      if (!await comes(page)) return 'not there on its day';
      await minute(page); await sleep(600);
      if (!await isUp(page)) return 'gone before its day was over';
      return page.click('#pop-h0', { timeout: 2000 }).then(() => '', () => 'its words take no press');
    }, true);
    if (was) return was;
    await sleep(left(1));
    if (!await isUp(page)) return 'gone from under whoever was reading it';
    await minute(page);
    if (!await goes(page)) return 'still up after its day';
    await page.evaluate(() => localStorage.clear()); await v.again(page); await sleep(600);
    return await isUp(page) && 'there at the next visit, its day over';
  }],
  ["it comes up by itself on a page that's open, at its minute; the radio plays on, and no key gets to it", async (v) => {
    const { page, was, until: left } = await early(v, 'laugh', play), wrong = [];
    if (!was) return 'the radio never played';
    const before = await radio(page); if (await isUp(page)) return 'up before its time';
    if (!await comes(page, left(10))) return 'it never came';
    if (left(0) > 0) wrong.push(`${left(0) / 1000} s early`);
    for (const key of ['Space', 'Enter', 'ArrowRight', '2', 'b']) await page.keyboard.press(key);
    await sleep(300);
    if (!await isUp(page)) wrong.push('a key meant for the radio closed it');
    wrong.push(differs(await radio(page), before));
    await meant(page); await page.keyboard.press('Escape'); await goes(page);
    wrong.push(differs(await radio(page), before));
    return wrong.filter(Boolean).join('; ');
  }],
  // The night of 3 January 2027 has two, the pirates' and one that names no station: the page looked for its pop-ups every 5
  // seconds and brought new stations on the dial every 15, so one came up alone, and the other once it was closed (audit A19).
  // Here this week is without a station that the next one has, and the page's clock is set a few seconds short of its turn.
  ["over a new station's first minute, a page that's open has the station on its dial and the night's pop-ups in one box", async (v) => {
    const week = typeof WEEK.src === 'string' ? JSON.parse(fs.readFileSync(path.join(root, WEEK.src), 'utf8')) : WEEK, { mission, ...without } = week.catalog;
    const next = new Date(Date.parse(week.from + 'T00:00:00Z') + 7 * DAY * 1000).toISOString().slice(0, 10), weeks = [{ ...week, catalog: without }, { ...week, from: next, catalog: { ...without, mission } }];
    const turn = [4, 5].map((h) => Date.parse(`${next}T0${h}:00:00Z`)).find((t) => new Intl.DateTimeFormat('en-US', { timeZone: 'America/New_York', hour: 'numeric', hourCycle: 'h23' }).format(t) === '00') / 1000;
    for (let s = 5; s < 200; s *= 2) {
      const on = turn - s - Date.now() / 1000, news = [pop('the station', ['mission'], turn - Date.now() / 1000), pop('the feature', [], turn - Date.now() / 1000)];
      const page = await v.visit(news, { at: `?debug=1&days=${on / DAY}`, weeks, first: () => { const every = window.setInterval; window.setInterval = (f, ms, ...a) => every(f, ms === 15000 ? 1e9 : ms, ...a); } }), left = () => (turn - on) * 1000 - Date.now();
      if (left() < 2000) { await page.close(); continue; }
      const had = await page.evaluate(() => window.SKY.STATIONS.some((S) => S.key === 'mission')); if (had) return 'the station was on the dial before its week';
      if (await isUp(page)) return 'up before its time';
      if (!await comes(page, left() + 8000)) return 'it never came';
      return differs(await box(page), { titles: ['The news of the station', 'The news of the feature'], posters: ['mission'] });
    }
    return "the page never opened before its week's turn";
  }],
  ["it waits for a hand that's on the radio, and five seconds more", async (v) => {
    const { page, until: left } = await early(v, 'rocket', async (page) => {
      await page.evaluate(() => { const b = document.querySelector('#pop'); addEventListener('pointerup', () => { window.LEFT = performance.now(); }, true); new MutationObserver(() => { if (b.open) window.CAME = performance.now(); }).observe(b, { attributes: true }); });
      const k = await page.locator('#tuneKnob').boundingBox(); await page.mouse.move(k.x + k.width / 2, k.y + k.height / 2); await page.mouse.down();
    });
    await sleep(left(1.5));
    if (await isUp(page)) return 'up under a hand';
    await page.mouse.up();
    if (!await comes(page, 15000)) return 'it never came';
    const waited = await page.evaluate(() => (window.CAME - window.LEFT) / 1000);
    return !(waited > 4.9) && `up ${waited} s after the hand let go`;
  }],
  ["it waits for a tab that's out of sight, and for a page that lies over the radio", async (v) => {
    const { page, until: left } = await early(v, 'rocket', (page) => page.evaluate(() => { window.HID = true; Object.defineProperty(Document.prototype, 'hidden', { configurable: true, get: () => window.HID }); }));
    await sleep(left(1));
    if (await isUp(page)) return 'up where nobody sees it';
    await page.evaluate(() => { document.querySelector('#over').showModal(); window.HID = false; }); await ask(page); await sleep(700);
    if (await isUp(page)) return 'up over a page';
    await page.evaluate(() => document.querySelector('#over').close());
    return !await comes(page) && 'it never came';
  }],
  ["a press in its first moment, meant for what it covers, does nothing", async (v) => {
    // On a machine that takes longer to draw the box than that moment is, as GitHub's Mac did (28 Dec 2026).
    const page = await v.visit([pop('a', ['rocket'])], { first: () => { const show = HTMLDialogElement.prototype.showModal; HTMLDialogElement.prototype.showModal = function () { show.call(this); if (this.id !== 'pop') return; for (const t = performance.now(); performance.now() - t < 800;); setTimeout(() => { for (const s of ['#popShut', '.pop-tune', '.pop-foot a']) this.querySelector(s).click(); window.PRESSED = true; }); }; } });
    await until(() => page.evaluate(() => window.PRESSED).catch(() => true)); await sleep(200);
    if (!page.url().endsWith('/') || !await isUp(page) || (await radio(page)).on) return 'it answered one';
    await meant(page); await page.click('#popShut');
    return !await goes(page) && 'and nothing closes it after that';
  }],
  ['Tune in turns the radio on, at that station; two that share a frequency share a press', async (v) => {
    const page = await v.visit([pop('a', ['rocket', 'laugh'])]);
    await comes(page); await meant(page); await page.click('.pop-tune[data-tune="laugh"]');
    if (!await until(async () => { const r = await radio(page); return r.on && r.tuned === 'laugh'; })) return `the radio is at ${JSON.stringify(await radio(page))}`;
    const two = await v.tab('?popup=840', [pop('840', ['kotw', 'wemp'], 3600)]); await comes(two);
    return differs(await box(two), { up: true, posters: ['kotw', 'wemp'], tunes: 1 });
  }],
  ["a show's title in its words is in italics, and nothing else in them is taken for HTML", async (v) => {
    const page = await v.visit([pop('a', ['rocket'], -60, { title: 'More *Gunsmoke*', text: '*Amos ’n’ Andy* & <b>more</b>, or *The Shadow*.' })]); await comes(page);
    const got = await page.evaluate(() => [...document.querySelectorAll('#pop h2, #pop section p')].map((x) => [x.innerHTML, ...[...x.querySelectorAll('i')].map((i) => getComputedStyle(i).fontStyle)].join(' ')));
    const want = ['More <i>Gunsmoke</i> italic', '<i>Amos ’n’ Andy</i> &amp; &lt;b&gt;more&lt;/b&gt;, or <i>The Shadow</i>. italic italic'];
    return got.join() !== want.join() && `it has ${got.join(' | ')}`;
  }],
  ['more than two stations are stamps, as the presets are: each says what a press does, and tunes in and closes it', async (v) => {
    const page = await v.visit([pop('a', ['laugh', 'rocket', 'nocturne'])]); await comes(page);
    const off = differs(await box(page), { up: true, posters: [], tunes: 3, stamps: ['Tune in to WHAH 1240 AM Laugh Line', 'Tune in to KRCT 900 AM Rocket', 'Tune in to WNOT 89.5 FM Nocturne'] });
    if (off) return off;
    await meant(page); await page.click('.pop [data-tune="nocturne"]');
    if (!await goes(page)) return 'still up after the press';
    return !await until(async () => { const r = await radio(page); return r.on && r.band === 'FM' && r.tuned === 'nocturne'; }) && `the radio is at ${JSON.stringify(await radio(page))}`;
  }],
  // 840's, 94.5's and the weather's, of 11 January 2027, were the first three to share a box.
  ["in a box of three every station is a stamp, two that share a frequency as well, and the third's title is in sight", async (v) => {
    const page = await v.visit([pop('a', ['kotw', 'wemp'], 3600), pop('b', ['rocket'], 3000), pop('c', [], 2400)], { at: '?popup=a,b,c' }); await comes(page);
    const off = differs(await box(page), { titles: ['The news of a', 'The news of b', 'The news of c'], posters: [], tunes: 3, stamps: ['Tune in to KOTW 840 AM Hometown Radio', 'Tune in to WEMP 840 AM News/Talk', 'Tune in to KRCT 900 AM Rocket'] });
    if (off) return off;
    const seen = await page.evaluate(() => ({ how: [...document.querySelectorAll('.pop-how')].map((x) => x.textContent), third: document.querySelector('#pop-h2').getBoundingClientRect().bottom < document.querySelector('.pop-foot').getBoundingClientRect().top }));
    return differs(seen, { how: ['Press one to tune in.', 'Press it to tune in.'], third: true });
  }],
  ["a feature's has a press that goes to it", async (v) => {
    const page = await v.visit([pop('a', [], -60, { link: ['See the Radio Log', '#log'] })]);
    await comes(page); await meant(page); await page.click('.pop-go'); await goes(page);
    return !await until(() => page.evaluate(() => Math.abs(document.querySelector('#log').getBoundingClientRect().top) < 80)) && "the page isn't at the Radio Log";
  }],
  ["one only a newer build has comes up on a page that's playing, and loads that build when it's asked to", async (v) => {
    const page = await v.visit([]);
    if (!await play(page)) return 'the radio never played';
    v.version = { build: 'newer', popups: [pop('new', ['nowhere'])] };
    await page.evaluate(() => { window.MARK = 1; }); await ask(page);
    if (!await comes(page)) return 'it never came';
    const b = await box(page), wrong = differs(b, { titles: ['The news of new'], posters: [], tunes: 0 }); if (wrong) return wrong;
    await meant(page); await page.click('[data-load]');
    return !await until(() => page.evaluate(() => !window.MARK && !!window.SKY).catch(() => false)) && 'the page never loaded again';
  }],
  ['a newer build waits until the pop-up is closed', async (v) => {
    const page = await v.visit([pop('a', ['rocket'])]); await comes(page);
    v.version = { build: 'newer', popups: [] };
    await page.evaluate(() => { window.MARK = 1; }); await ask(page); await sleep(800);
    if (!await page.evaluate(() => window.MARK && document.querySelector('#pop').open)) return 'the page loaded again under it';
    await page.click('#popShut');
    return !await until(() => page.evaluate(() => !window.MARK && !!window.SKY).catch(() => false)) && 'and once it was closed the page never did';
  }],
  ["looked over before its day (?popup=), or in a rehearsal, it isn't used up", async (v) => {
    const pops = [pop('b', ['rocket'], 3600), pop('a', ['rocket'])], page = await v.visit(pops, { at: '?popup=a,b' }), wrong = [];
    await comes(page); wrong.push(differs(await box(page), { titles: ['The news of b', 'The news of a'] })); await meant(page); await page.click('#popShut'); await goes(page);
    await v.again(page, '?popup=a,b'); await sleep(600); if (await isUp(page)) wrong.push('back in the same tab');
    const later = await v.tab('?debug=1&days=0.02'); await comes(later); wrong.push(differs(await box(later), { titles: ['The news of a'] })); await meant(later); await later.click('#popShut'); await goes(later);
    const real = await v.tab(); await comes(real); wrong.push(differs(await box(real), { titles: ['The news of a'] }));
    return wrong.filter(Boolean).join('; ');
  }],
  ["only those who knew the site before see it: not on a first visit, nor if it was there when they first came", async (v) => {
    const wrong = [], look = async (page, up, who) => { if (!up) await sleep(600); if ((up ? await comes(page) : await isUp(page)) !== up) wrong.push(`${up ? 'not ' : ''}up for ${who}`); };
    const visitors = [ // who they are, what their browser has, the hours since the pop-up's day began, and whether they see it
      ['somebody who came 13 hours ago, before it', came(13), 10, true], ['somebody who came 11 hours ago, before it', came(11), 10, false], ['somebody who came 13 hours ago, after it', came(13), 14, false],
      ['somebody who came before that was kept', { 'needle-dial.v1': '{}' }, 1, true], ['somebody whose clock was ahead', came(-48), 1, true],
    ];
    for (const [who, had, hours, up] of visitors) await look(await v.visit([pop('a', ['rocket'], -hours * 3600)], { had }), up, who);
    const page = await v.visit([pop('a', ['rocket'])], { had: {} });
    await look(page, false, 'a newcomer'); await v.again(page); await look(page, false, 'a newcomer, the page loaded again'); await look(await v.tab(), false, 'a newcomer, in another tab');
    const kept = await page.evaluate(() => Date.now() / 1000 - localStorage.getItem('needle-dial.came')); if (!(kept >= 0 && kept < 120)) wrong.push(`a newcomer's browser has them down as here since ${kept} s ago`);
    await look(await v.tab('?popup=a'), true, 'a newcomer who asks for it');
    return wrong.join('; ');
  }],
  ['with what the browser kept damaged, it shows and closes; to a browser that keeps nothing, every visit is the first', async (v) => {
    const page = await v.visit([pop('a', ['rocket'])]);
    await page.evaluate(() => localStorage.setItem('needle-dial.popups', '{"a')); await v.again(page);
    if (!await comes(page)) return 'not shown over damaged storage';
    await meant(page); await page.click('#popShut'); await goes(page); await v.again(page); await sleep(600);
    if (await isUp(page)) return 'back, after damaged storage';
    await page.addInitScript(() => { for (const f of ['getItem', 'setItem']) Storage.prototype[f] = () => { throw new DOMException('refused', 'SecurityError'); }; }); await v.again(page); await sleep(600);
    return await isUp(page) && 'shown in a browser that keeps nothing';
  }],
  // One by itself shows whole, on each screen, with nothing over anything else and room for a thumb on each press. Two show
  // every Tune in on a tablet and a computer. On a phone they scroll, but the way out stays, and the first's Tune in shows,
  // and the second's title, to say there's more: the longest there may be on one phone, and the page's own on every screen,
  // as closing the box closes both. The last Tune in ends clear of the rule over the way out.
  ['the longest there may be, and each of the page’s own, fits a small phone, a phone on its side, a tablet and a computer', async (v) => {
    const long = { title: 'Two new stations on 1240', text: 'Words of the usual length, as many of them as there may be. '.repeat(5).slice(0, 279) + '.' }, wrong = [];
    const own = JSON.parse(OWN), made = [pop('one', ['rocket'], -60, long), pop('two', ['rocket', 'laugh'], -60, long), pop('fact', [], -60, { ...long, link: ['See the Radio Log', '#log'] }), pop('six', ['laugh', 'whodunit', 'midnight', 'rocket', 'saddle', 'jukebox'], -60, long)];
    const page = await v.visit([...own, ...made], { at: '?popup=none' });
    const days = [...new Set(own.map((p) => p.at))].map((at) => own.filter((p) => p.at === at).map((p) => p.id)).filter((ids) => ids.length > 1); // the page's own that come on the same day, so in one box
    for (const ids of [...[...own, ...made].map((p) => [p.id]), ['one', 'two'], ['two', 'six'], ...days]) {
      await v.fresh(page, `?popup=${ids}`); await comes(page);
      for (const [width, height] of SCREENS) {
        await page.setViewportSize({ width, height }); await page.evaluate(() => new Promise((r) => { requestAnimationFrame(() => requestAnimationFrame(r)); }));
        const off = await page.evaluate(([alone, own, spare]) => {
          const b = document.querySelector('#pop'), of = (s) => [...b.querySelectorAll(s)].map((e) => [e.textContent.trim().slice(0, 24), e.getBoundingClientRect()]), out = [], B = b.getBoundingClientRect();
          const parts = [...of('h2'), ...of('section p'), ...of('[data-tune]'), ...of('a.pop-go'), ...of('.pop-foot button'), ...of('.pop-foot a')], inside = ([, r]) => r.top >= B.top && r.bottom <= B.bottom && r.left >= B.left && r.right <= B.right;
          const peek = own ? 16 : innerWidth === 390 ? 24 : 0; // px of the second's title that have to show
          if (B.top < 0 || B.left < 0 || B.right > innerWidth || B.bottom > innerHeight || document.documentElement.scrollWidth > innerWidth) out.push('the box is wider or taller than the window');
          for (const x of alone ? parts : [...of('.pop-foot button'), ...of('.pop-foot a'), ...(peek ? of('#pop-h1').map(([t, r]) => [t, { ...r.toJSON(), bottom: r.top + peek }]) : [])]) if (!inside(x) || (!alone && x[1].bottom > document.querySelector('.pop-foot').getBoundingClientRect().top && b.querySelector('#pop-h1').textContent.startsWith(x[0]))) out.push(`“${x[0]}” is out of it`);
          if (alone) for (const [i, [s, p]] of parts.entries()) for (const [t, q] of parts.slice(i + 1)) if (p.left < q.right - 1 && q.left < p.right - 1 && p.top < q.bottom - 1 && q.top < p.bottom - 1) out.push(`“${s}” is over “${t}”`);
          if (!alone) {
            const words = b.querySelector('#popIn'), room = () => { const top = b.querySelector('.pop-foot').getBoundingClientRect().top; return of('[data-tune]').map(([, r]) => Math.round(top - r.bottom)); };
            const show = innerWidth >= 768 && innerHeight >= 720 ? room() : innerWidth === 390 ? room().slice(0, 1) : [];
            if (show.some((px) => px < 0)) out.push(`a Tune in is cut off (${show} px to spare)`);
            words.scrollTop = 1e6; if (b.classList.contains('long') && room().pop() < 10) out.push(`scrolled to the end, the last Tune in is ${room().pop()} px from the rule`); words.scrollTop = 0;
          }
          for (const [t, r] of [...of('[data-tune]'), ...of('a.pop-go'), ...of('.pop-foot button'), ...of('.pop-foot a')]) if (r.height < 44) out.push(`“${t}” is ${Math.round(r.height)} px tall`);
          const left = innerHeight - 24 - B.height, line = parseFloat(getComputedStyle(b.querySelector('section p')).lineHeight);
          if (alone && b.classList.contains('long')) out.push('it scrolls'); else if (spare && left < line) out.push(`it has ${Math.round(left)} px to spare, and in Safari its words may take a line more, ${Math.round(line)}`);
          let to = B.top, bare = 0; for (const [, r] of of('h2,section p,.rp,.presets button,.pop-go,.pop-foot button,.pop-foot a').sort((x, y) => x[1].top - y[1].top)) { bare = Math.max(bare, r.top - to); to = Math.max(to, r.bottom); }
          if (alone && Math.max(bare, B.bottom - to) > 48) out.push(`${Math.round(Math.max(bare, B.bottom - to))} px of it are bare`);
          return out;
        }, [ids.length === 1, days.includes(ids), ENGINE !== 'webkit' && ids.length === 1 && own.some((p) => p.id === ids[0])]);
        if (off.length) wrong.push(`${ids} at ${width} by ${height}: ${off.join(', ')}`);
      }
    }
    return wrong.join('; ');
  }],
  // Updates has each post out of sight until its day, and a script of its own shows it (SHOW, in tools/site_pages.py). So its
  // clock is set to the day's second minute, on each day still to come that has a pop-up, and today. Its headings stay in
  // sight beside what they head, in a wide window, so the first post itself has to be in the window, date and all, with no
  // rule over it.
  ["More in Updates opens on the day's post, at the top, and in a tab of its own while the radio plays", async (v) => {
    const page = await v.visit([pop('a', ['rocket'])]); await comes(page);
    const link = await page.evaluate(() => { const a = document.querySelector('.pop-foot a'), off = a.target; window.SKY.power(true); return { to: a.getAttribute('href'), off, on: a.target }; }), wrong = [];
    if (link.off || link.on !== '_blank') wrong.push(`the link's target is “${link.off}” with the radio off and “${link.on}” with it on`);
    const { entries } = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'src', 'updates.json'), 'utf8')), today = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/New_York' }).format(new Date());
    const flat = (s) => s.replace(/[‘’]/g, "'").replace(/[“”]/g, '"').replace(/\s/g, ' ').replace(/\*/g, '');
    for (const day of new Set([today, ...entries.filter((e) => e.popup && e.date > today).map((e) => e.date)])) {
      const news = await v.ctxs[0].newPage(); let got; await news.clock.setFixedTime(new Date(`${day}T05:02:00Z`)); // 12:02 AM in New York, or 1:02 in summer
      for (const [width, height] of [[390, 664], [1280, 800]]) {
        await news.setViewportSize({ width, height }); await news.goto('about:blank'); await news.goto(new URL(link.to, page.url()).href); await news.evaluate(() => document.fonts.ready);
        got = await news.evaluate(() => { const posts = [...document.querySelectorAll('#past article')].filter((x) => x.checkVisibility()), [first] = posts, top = (e) => e.getBoundingClientRect().top; return { titles: posts.map((x) => x.querySelector('h3').textContent), seen: top(first) >= 0 && top(first.closest('section').querySelector('h2')) >= 0 && first.querySelector('h3').getBoundingClientRect().bottom <= innerHeight, bare: getComputedStyle(first).borderTopWidth === '0px' }; });
        if (!got.seen || !got.bare) wrong.push(`on ${day}, ${width} px wide, ${got.seen ? 'the first has a rule over it' : "it doesn't open on them"}`);
      }
      const want = entries.filter((e) => e.text && e.date <= day).sort((a, b) => b.date.localeCompare(a.date)).map((e) => flat(e.title)), at = want.findIndex((t, i) => t !== flat(got.titles[i] || ''));
      if (at >= 0 || got.titles.length !== want.length) wrong.push(`on ${day}, it shows “${got.titles.join('”, “')}”, not “${want.join('”, “')}”`);
      await news.close();
    }
    return wrong.join('; ');
  }],
  ['a post under Coming up goes from there on its day, and the heading with the last of them, but not the way to the RSS feed', async (v) => {
    const page = await v.visit([]), wrong = [], posts = ['2027-05-03', '2027-05-04'].map((day) => `<article data-live="${Date.parse(`${day}T04:01Z`) / 1000}"><h3>${day}</h3></article>`), built = fs.readFileSync(path.join(root, 'updates.html'), 'utf8');
    const body = built.replace(/(<section><header><h2>Coming up[^]*?<\/section>\s*)?(<section>)(<header><h2>)So far([^]*?<\/header>)/, (all, soon, section, head, rss) => `${section}${head}Coming up${rss}<div><div id="soon">${posts.join('')}</div></div></section>${section}${head}So far${rss}`);
    for (const [day, want] of [['2027-05-03T04:00:59Z', 'Coming up, 2027-05-03, 2027-05-04'], ['2027-05-03T04:01Z', 'Coming up, 2027-05-04'], ['2027-05-04T17:00Z', '']]) { // 59 seconds past midnight in New York, 12:01 AM there, and noon the next day or so
      const news = await v.ctxs[0].newPage(); await news.clock.setFixedTime(new Date(day));
      await news.route('**/updates', (r) => r.fulfill({ status: 200, contentType: 'text/html', body })); await news.goto(new URL('updates', page.url()).href);
      const got = await news.evaluate(() => [...document.querySelector('#soon').closest('section').querySelectorAll('h2, h3')].filter((x) => x.checkVisibility()).map((x) => x.textContent).join(', '));
      if (got !== want) wrong.push(`on ${day} it has “${got}”, not “${want}”`);
      const feed = await news.evaluate(() => [...document.querySelectorAll('.rss a')].filter((x) => x.checkVisibility()).map((x) => `${x.closest('section').querySelector('h2').textContent}: ${x.textContent}`).join(', ')), under = want ? 'Coming up' : 'So far';
      if (feed !== `${under}: Follow by RSS`) wrong.push(`on ${day} the way to the feed is under “${feed}”, not ${under}`);
      await news.close();
    }
    return wrong.join('; ');
  }],
  ['axe-core finds nothing wrong with it, on a phone and a computer, light and dark', async (v) => {
    const pops = [pop('a', ['rocket', 'laugh']), pop('b', [], -120, { link: ['See the Radio Log', '#log'] })], wrong = [];
    for (const [width, height] of [[390, 664], [1440, 900]]) for (const colorScheme of ['light', 'dark']) {
      const page = await v.visit(pops, { viewport: { width, height }, colorScheme }); await comes(page);
      await page.hover('#popShut'); await page.evaluate(() => document.documentElement.style.setProperty('--grain', 'none')); await page.evaluate(AXE); // run as the test's own code, and on flat inks, as in Gate C
      const found = await page.evaluate(async () => (await window.axe.run('#pop', { runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'] }, resultTypes: ['violations'] })).violations.map((x) => `${x.id}: ${x.nodes.slice(0, 2).map((n) => n.target.join(' ')).join(', ')}`));
      if (found.length) wrong.push(`${width} px, ${colorScheme}: ${found.join('; ')}`);
    }
    return wrong.join(' | ');
  }],
];

(async () => {
  const words = process.argv.slice(2).join(' ').toLowerCase();
  const server = http.createServer(pages(root)).listen(0);
  const base = `http://localhost:${server.address().port}/`;
  const browser = await (ENGINE === 'chromium' ? pw.chromium.launch({ executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome', args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] })
    : ENGINE === 'firefox' ? pw.firefox.launch({ firefoxUserPrefs: { 'media.autoplay.default': 0, 'media.autoplay.blocking_policy': 0, 'media.volume_scale': '0.0' } }) : pw.webkit.launch());
  // A visitor, with a browser of their own: visit opens the page with these pop-ups in place of its own, tab opens it again
  // beside that, again loads it again, and fresh does so with nothing kept in the tab. They first came a week ago, unless
  // had says what else their browser has of the site's: nothing, for a newcomer. weeks stand in for the page's own. version is what the site says of its
  // newest build. The page looks for one that's due every quarter of a second here, not every five.
  const visitor = () => {
    const v = { ctxs: [], errors: [], pops: [], version: null };
    const ready = async (page, at = '') => { await page.goto(base + at); await page.waitForFunction(() => window.SKY); return page; };
    v.tab = async (at, pops) => {
      if (pops) v.pops = pops;
      const page = await v.ctxs[v.ctxs.length - 1].newPage(); page.on('pageerror', (e) => { if (!CUT_OFF.test(String(e))) v.errors.push(String(e)); }); page.on('console', (m) => { if (m.type() === 'error' && ENGINE === 'chromium') v.errors.push(m.text()); });
      return ready(page, at);
    };
    v.visit = async (pops, { at, first, weeks, had = came(7 * 24), ...how } = {}) => {
      const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 }, ...how }); v.ctxs.push(ctx); v.pops = pops;
      await ctx.route(/archive\.org\/metadata/, (r) => r.fulfill({ status: 200, body: '{}' }));
      await ctx.route(/archive\.org\/download/, (r) => r.fulfill({ status: 200, contentType: 'audio/wav', body: SILENCE }));
      await ctx.route((u) => u.origin + '/' === base && u.pathname === '/', (r) => (r.request().method() === 'HEAD' ? r.continue() : r.fulfill({ status: 200, contentType: 'text/html', body: (weeks ? HTML.replace(LIST, () => `<script id="catalog" type="application/json">${JSON.stringify(weeks).replace(/</g, '\\u003c')}</script>`) : HTML).replace(BLOCK, () => `<script id="popups" type="application/json">${JSON.stringify(v.pops)}</script>`) })));
      await ctx.route('**/version.json*', (r) => (v.version ? r.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(v.version) }) : r.continue()));
      await ctx.addInitScript(() => { const every = window.setInterval; window.setInterval = (f, ms, ...a) => every(f, ms === 5000 ? 250 : ms, ...a); });
      await ctx.addInitScript((had) => { try { for (const [k, x] of Object.entries(had)) if (localStorage.getItem(k) === null) localStorage.setItem(k, x); } catch (e) {} }, had);
      if (first) await ctx.addInitScript(first);
      return v.tab(at);
    };
    v.again = (page, at) => ready(page, at);
    v.fresh = async (page, at) => { await page.evaluate(() => sessionStorage.clear()); return ready(page, at); };
    return v;
  };
  const runs = CHECKS.map(([name, go]) => ({ name, go })).filter((r) => r.name.toLowerCase().includes(words));
  // Four at a time; printed in order.
  let next = 0;
  await Promise.all([0, 1, 2, 3].map(async () => {
    while (next < runs.length) {
      const r = runs[next++], v = visitor();
      try { r.wrong = await r.go(v) || v.errors.join(' | '); } catch (e) { r.wrong = String(e).split('\n')[0]; }
      for (const c of v.ctxs) await c.close();
    }
  }));
  await browser.close(); server.close();
  for (const r of runs) console.log(`${r.wrong ? 'FAIL' : 'PASS'}  ${r.name}${r.wrong ? `\n      ${r.wrong}` : ''}`);
  const failed = runs.filter((r) => r.wrong).length;
  console.log((ENGINE === 'chromium' ? '' : `${ENGINE}: `) + (failed ? `${failed} of ${runs.length} checks of the pop-ups failed` : `all ${runs.length} checks of the pop-ups passed`));
  process.exitCode = failed || !runs.length ? 1 : 0;
})();
