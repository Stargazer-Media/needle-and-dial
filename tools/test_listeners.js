// SPDX-License-Identifier: MPL-2.0
// The listener count's part of the page (src/page/10-company.js, docs/listeners.md), on the built site in headless Chrome:
// node tools/test_listeners.js (build first with tools/build.py)
//
// The live site's address is answered from dist/, and the count's program by a stand-in here, so nothing leaves this machine.
// The program itself is tried by npm test in listeners/. It checks what a radio tells it and when, what the ticket says of its
// answers, and that the radio plays on without it. A radio is counted once it has stayed ten seconds on a station, and this
// waits as long: about half a minute, five radios at a time.
//
// Needs Chrome (CHROME_PATH, or /usr/bin/google-chrome) and playwright-core. It prints each check and exits 1 if any fails.
const fs = require('fs');
const http = require('http');
const path = require('path');
let pw;
try { pw = require('playwright-core'); } catch (e) { pw = require('playwright'); }
const noPopups = require('./no_popups.js');
const { TYPES, fileAt, pages } = require('./serve.js');

const ROOT = path.join(__dirname, '..'), DIST = path.join(ROOT, 'dist');
const { url: SITE, listeners: AT } = JSON.parse(fs.readFileSync(path.join(ROOT, 'src', 'site.json'), 'utf8'));
const SILENCE = (() => { const sr = 8000, n = sr * 60, b = Buffer.alloc(44 + n * 2); b.write('RIFF', 0); b.writeUInt32LE(36 + n * 2, 4); b.write('WAVEfmt ', 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22); b.writeUInt32LE(sr, 24); b.writeUInt32LE(sr * 2, 28); b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write('data', 36); b.writeUInt32LE(n * 2, 40); return b; })();
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function until(ask, ms) { const t = Date.now(); for (;;) { const v = await ask(); if (v || Date.now() - t > ms) return v; await sleep(50); } }

(async () => {
  const server = http.createServer(pages(DIST)).listen(0), local = `http://localhost:${server.address().port}/`;
  const browser = noPopups(await pw.chromium.launch({ executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome', args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio', '--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE localhost'] }));
  // A radio of its own for each check, with every connection it makes to the program: where to, what it has said, and how to
  // answer it. there: false leaves the real connection to fail, as where the program's gone or blocked.
  async function radio({ there = true, size = [1280, 800] } = {}) {
    const ctx = await browser.newContext({ serviceWorkers: 'block', viewport: { width: size[0], height: size[1] } }), page = await ctx.newPage(), r = { ctx, page, calls: [], wrong: [] };
    await ctx.addInitScript(() => addEventListener('securitypolicyviolation', (e) => console.error(`refused: ${e.effectiveDirective} ${e.blockedURI}`), true));
    await ctx.route(/^https:\/\//, (q) => {
      const u = new URL(q.request().url());
      if (/archive\.org$/.test(u.hostname)) return /metadata/.test(u.pathname) ? q.fulfill({ status: 200, body: '{}' }) : q.fulfill({ status: 200, contentType: 'audio/wav', body: SILENCE });
      const f = /cloudflareinsights/.test(u.hostname) ? null : fileAt(DIST, u.pathname === '/' ? '/index.html' : u.pathname);
      return f ? q.fulfill({ status: 200, contentType: TYPES[path.extname(f)], body: fs.readFileSync(f) }) : q.abort();
    });
    if (there) await page.routeWebSocket(/^wss:/, (ws) => { const c = { to: ws.url(), said: [], open: true, say: (m) => ws.send(m), end: () => ws.close() }; r.calls.push(c); ws.onMessage((m) => { if (m === 'here') ws.send('yes'); else c.said.push(m); }); ws.onClose(() => { c.open = false; }); });
    else page.on('websocket', (ws) => r.calls.push({ to: ws.url(), said: [] }));
    page.on('pageerror', (e) => r.wrong.push(String(e)));
    page.on('console', (m) => { if (m.type() === 'error' && /refused|Content Security/.test(m.text())) r.wrong.push(m.text()); });
    r.tune = (key) => page.evaluate((k) => { const S = window.SKY.STATIONS.find((x) => x.key === k); window.SKY.sweepTo(S.band, S.f, 1); }, key);
    r.on = async (at, key) => { await page.goto(at); await page.waitForFunction(() => window.SKY); await page.evaluate(() => window.SKY.power(true)); await r.tune(key); await page.waitForFunction((k) => window.SKY.TUNED && window.SKY.TUNED.key === k, key, { timeout: 8000 }); return Date.now(); };
    // what the ticket says of it: its words, how many strokes, and whether they can be seen
    r.ticket = () => page.evaluate(() => { const e = document.querySelector('#pWith'), i = e && e.querySelector('i'), s = e && e.querySelector('svg'), box = (x) => x.getBoundingClientRect(); return { says: e ? e.textContent : '', strokes: s ? s.querySelectorAll('path').length : 0, seen: !!s && box(s).bottom <= box(i).bottom + 1, more: e ? e.title : '' }; });
    r.says = (want) => until(async () => (await r.ticket()).says === want, 2500);
    r.called = (n = 1, ms = 15000) => until(() => r.calls.length >= n, ms);
    return r;
  }
  const CHECKS = [], one = (name, go, how) => CHECKS.push({ name, go, how });
  const bad = (what, got) => `${what}: ${JSON.stringify(got)}`;

  one('a radio is counted after ten seconds on a station, and the ticket says how many are there, if anyone else is', async (r) => {
    const t = await r.on(SITE, 'whodunit'); await r.called(); const waited = Date.now() - t, [c] = r.calls;
    if (!c || c.to !== AT || waited < 9000) return bad('called', [r.calls.map((x) => x.to), waited]);
    if (!await until(() => c.said.length, 2000) || c.said.join() !== 'whodunit new') return bad('said', c.said);
    c.say('whodunit 1'); await sleep(900); if ((await r.ticket()).says) return bad('alone', await r.ticket());
    const high = await r.page.evaluate(() => document.querySelector('#card .ptitle').getBoundingClientRect().top);
    c.say('whodunit 2'); await r.says('2 listening'); let k = await r.ticket(); if (k.says !== '2 listening' || k.strokes !== 2 || !k.seen || !/^You and one other /.test(k.more)) return bad('two', k);
    await r.page.focus('#card .links a'); c.say('whodunit 7'); await r.says('7 listening'); k = await r.ticket(); if (k.strokes !== 7 || !/^You and six others /.test(k.more)) return bad('seven', k);
    if (!await r.page.evaluate(() => document.activeElement.matches('#card .links a'))) return 'the keyboard lost its place on the ticket';
    c.say('rocket 9'); await sleep(900); k = await r.ticket(); if (k.says !== '7 listening') return bad("another station's number", k);
    c.say('whodunit 1204'); await r.says('1,204 listening'); k = await r.ticket(); if (k.says !== '1,204 listening' || k.strokes) return bad('a crowd', k);
    return await r.page.evaluate(() => document.querySelector('#card .ptitle').getBoundingClientRect().top) !== high && 'the count moves the lines under it';
  });
  one('one that leaves a station is gone from it at once, is counted at the next after ten seconds there, and is let go of by the power', async (r) => {
    await r.on(SITE, 'whodunit'); await r.called(); const [c] = r.calls; await until(() => c.said.length, 2000); c.say('whodunit 3'); if (!await r.says('3 listening')) return bad('three', await r.ticket());
    await r.tune('rocket'); await r.page.waitForFunction(() => window.SKY.TUNED && window.SKY.TUNED.key === 'rocket'); const t = Date.now();
    if (!await until(() => c.said.length === 2, 1500) || c.said[1] !== '' || !await r.says('')) return bad('left', [c.said, await r.ticket()]);
    c.say('whodunit 2'); await until(() => c.said.length === 3, 13000); if (c.said[2] !== 'rocket new' || Date.now() - t < 9000 || r.calls.length > 1) return bad('the next', [c.said, Date.now() - t, r.calls.length]);
    if ((await r.ticket()).says) return bad("the last station's number", await r.ticket());
    await r.page.evaluate(() => window.SKY.power(false)); return !await until(() => !c.open, 2000) && 'still connected with the power off';
  });
  one("when the connection's lost the ticket says nothing, and the radio asks again, as the same listener", async (r) => {
    await r.on(SITE, 'whodunit'); await r.called(); const [c] = r.calls; await until(() => c.said.length, 2000); c.say('whodunit 4'); if (!await r.says('4 listening')) return bad('four', await r.ticket());
    const t = Date.now(); c.end(); if (!await r.says('')) return bad('lost', await r.ticket());
    await r.called(2, 9000); const d = r.calls[1]; if (!d || Date.now() - t < 4500) return bad('again', [r.calls.length, Date.now() - t]);
    await until(() => d.said.length, 2000); d.say('whodunit 3'); return (!await r.says('3 listening') || d.said.join() !== 'whodunit again') && bad('back', [d.said, await r.ticket()]);
  });
  one("the owner's own radio, marked by the ratings book's page, is on the ticket and not in the book, from the moment it's marked", async (r) => {
    await r.on(SITE, 'whodunit'); await r.called(); const [c] = r.calls; await until(() => c.said.length, 2000);
    const book = await r.ctx.newPage(), mark = (as) => book.evaluate((x) => { if (x) localStorage.setItem('needle-dial.own', x); else localStorage.removeItem('needle-dial.own'); }, as);
    await book.goto(`${SITE}about`); await mark('1'); await until(() => c.said.length === 2, 2000); c.say('whodunit 2'); if (c.said[1] !== 'whodunit' || !await r.says('2 listening')) return bad('marked', [c.said, await r.ticket()]);
    await mark(''); await until(() => c.said.length === 3, 2000); return (c.said[2] !== 'whodunit again' || r.calls.length > 1) && bad('not marked any more', c.said);
  });
  one("with the program gone, or blocked, the radio's as ever, and the page's policy isn't why", async (r) => {
    await r.on(SITE, 'rocket'); await r.called(2, 22000); const k = await r.ticket(), on = await r.page.evaluate(() => window.SKY.TUNED && window.SKY.TUNED.key);
    return (r.calls.length !== 2 || r.calls[0].to !== AT || k.says || on !== 'rocket') && bad('gone', [r.calls, k, on]);
  }, { there: false });
  one("a preview counts its own, apart from the site's", async (r) => { await r.on(`${SITE}preview.html`, 'whodunit'); await r.called(); return (r.calls.length !== 1 || r.calls[0].to !== AT.replace('.', '-preview.')) && bad('called', r.calls.map((c) => c.to)); });
  for (const [where, at] of [['on this computer', local], ["at somebody else's address", 'https://somebody-else.test/']]) one(`a copy of the site ${where} counts nowhere`, async (r) => { await r.on(at, 'whodunit'); await sleep(12500); return r.calls.length && bad('called', r.calls.map((c) => c.to)); });
  one('on the smallest phone the tally goes where there is no room for it, and the number stays, on one line', async (r) => {
    await r.on(SITE, 'whodunit'); await r.called(); const [c] = r.calls; await until(() => c.said.length, 2000);
    const line = () => r.page.evaluate(() => { const k = document.querySelector('#card .kicker'), w = document.querySelector('#pWith'), b = (e) => e.getBoundingClientRect(); return { high: Math.round(b(k).height), in: b(w.lastElementChild || w).right <= b(document.querySelector('#card')).right && b(w.lastElementChild || w).left > b(k).left }; });
    const kick = (words) => r.page.evaluate((w) => { document.querySelector('#card .kicker').firstElementChild.textContent = w; }, words); // whatever's on the air, the line says this
    await kick('A word from our sponsor'); const was = await line(); c.say('whodunit 25'); await r.says('25 listening'); await kick('A word from our sponsor'); const many = await r.ticket(), now = await line();
    c.say('whodunit 3'); await r.says('3 listening'); await kick('Now playing'); const few = await r.ticket();
    return (many.strokes !== 25 || many.seen || !few.seen || now.high !== was.high || !now.in) && bad('320 px', { was, now, many, few });
  }, { size: [320, 640] });

  const all = AT ? CHECKS : []; let next = 0; // no address in src/site.json: the site counts no listeners
  await Promise.all([0, 1, 2, 3, 4].map(async () => {
    while (next < all.length) {
      const c = all[next++], r = await radio(c.how);
      try { c.why = await c.go(r) || r.wrong.join('; '); } catch (e) { c.why = String(e).split('\n')[0]; } finally { await r.ctx.close(); }
    }
  }));
  await browser.close(); server.closeAllConnections(); server.close();
  for (const c of all) console.log(`${c.why ? 'FAIL' : 'PASS'}  ${c.name}${c.why ? `\n      ${c.why}` : ''}`);
  const failed = all.filter((c) => c.why).length;
  console.log(failed ? `${failed} of ${all.length} checks of the listener count failed` : all.length ? `all ${all.length} checks of the listener count passed` : 'the site has no listener count (listeners, in src/site.json): nothing to check');
  process.exitCode = failed ? 1 : 0;
})();
