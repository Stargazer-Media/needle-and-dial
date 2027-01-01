// SPDX-License-Identifier: MPL-2.0
// The radio's error reports (src/faults.js, docs/faults.md), on the built site in headless Chrome:
// node tools/test_faults.js (build first with tools/build.py)
//
// The live site's address is answered from dist/, and what's sent to the reports' program is kept here, so nothing leaves this
// machine. The program itself is tried by npm test in listeners/. Each failure is made on purpose: a page that stops as it
// starts, one the browser can't read, a schedule that doesn't come, a recording that isn't there. A recording gets three tries,
// eight seconds apart, so this takes about half a minute, five radios at a time. First, without a browser, what the script makes
// of other browsers' names and of the way each one writes where an error came from.
//
// Needs Chrome (CHROME_PATH, or /usr/bin/google-chrome) and playwright-core. It prints each check and exits 1 if any fails.
const fs = require('fs');
const http = require('http');
const path = require('path');
const vm = require('vm');
let pw;
try { pw = require('playwright-core'); } catch (e) { pw = require('playwright'); }
const noPopups = require('./no_popups.js');
const { TYPES, fileAt, pages } = require('./serve.js');

const ROOT = path.join(__dirname, '..'), DIST = path.join(ROOT, 'dist');
const { url: SITE, faults: AT } = JSON.parse(fs.readFileSync(path.join(ROOT, 'src', 'site.json'), 'utf8'));
const { build: BUILD } = JSON.parse(fs.readFileSync(path.join(DIST, 'version.json'), 'utf8'));
const PAGE = fs.readFileSync(path.join(DIST, 'index.html'), 'utf8');
const SILENCE = (() => { const sr = 8000, n = sr * 60, b = Buffer.alloc(44 + n * 2); b.write('RIFF', 0); b.writeUInt32LE(36 + n * 2, 4); b.write('WAVEfmt ', 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22); b.writeUInt32LE(sr, 24); b.writeUInt32LE(sr * 2, 28); b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write('data', 36); b.writeUInt32LE(n * 2, 40); return b; })();
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function until(ask, ms) { const t = Date.now(); for (;;) { const v = await ask(); if (v || Date.now() - t > ms) return v; await sleep(50); } }
const bad = (what, got) => `${what}: ${JSON.stringify(got)}`;

// What the script by itself says of a browser that gives its name as ua, of an error there, and of the promises that failed.
function alone(ua, { touch = 0, error, stack, line, at = SITE } = {}) {
  const sent = [], on = {}, window = { SKY: {} };
  const e = Object.assign(new TypeError('a secret of the listener’s'), { stack }), u = new URL(at);
  class ErrorEvent { constructor(x) { Object.assign(this, x); } }
  vm.runInNewContext(fs.readFileSync(path.join(ROOT, 'src', 'faults.js'), 'utf8').replace('__TO__', JSON.stringify({ at: AT, site: u.origin, build: 'abc1234' })), {
    window, location: u, navigator: { userAgent: ua, maxTouchPoints: touch, onLine: true }, matchMedia: () => ({ matches: false }), fetch: (to, how) => { sent.push(JSON.parse(how.body)); return Promise.resolve(); },
    addEventListener: (k, f) => { on[k] = f; }, setInterval: () => 0, clearInterval: () => {}, document: {}, ErrorEvent });
  if (stack) on.unhandledrejection({ reason: e }); else if (error) on.error(new ErrorEvent({ filename: at, lineno: line, colno: 7, error: e })); else window.FAULT('archive');
  return sent[0] || {};
}
const SAFARI = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.1 Mobile/15E148 Safari/604.1', IOS = SAFARI.replace(/Version.*/, 'Mobile/23B85');
const MAC = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.1 Safari/605.1.15', WINDOWS = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36';
const ANDROID = 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Mobile Safari/537.36', FIREFOX = 'Mozilla/5.0 (X11; Linux x86_64; rv:146.0) Gecko/20100101 Firefox/146.0';
const NAMES = [[SAFARI, 'Safari 26', 'iPhone'], [MAC, 'Safari 26', 'Mac'], [MAC, 'Safari 26', 'iPad', 5], [WINDOWS, 'Chrome 143', 'Windows'], [`${WINDOWS} Edg/143.0.0.0`, 'Edge 143', 'Windows'], [`${WINDOWS} OPR/125.0.0.0`, 'Opera 125', 'Windows'],
  [ANDROID, 'Chrome 143', 'Android'], [ANDROID.replace('Chrome/', 'SamsungBrowser/29.0 Chrome/'), 'Samsung Internet 29', 'Android'], [FIREFOX, 'Firefox 146', 'Linux'], [SAFARI.replace('Version/26.1', 'CriOS/143.0.7499.92'), 'Chrome 143', 'iPhone'], [SAFARI.replace('Version/26.1', 'FxiOS/146.0'), 'Firefox 146', 'iPhone'],
  [`${IOS} [FBAN/FBIOS;FBAV/540.0.0.1;FBDV/iPhone17,1]`, 'Facebook', 'iPhone'], [`${IOS} Instagram 410.0.0.1 (iPhone17,1; iOS 26_1; en_US)`, 'Instagram', 'iPhone'], [`${IOS} Twitter for iPhone/11.40`, 'X', 'iPhone'], [IOS, 'another browser', 'iPhone'],
  ['Mozilla/5.0 (X11; CrOS x86_64 14541.0.0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36', 'Chrome 143', 'ChromeOS'], ['Something/1.0', 'another browser', 'another system']];
const LINK = `${SITE}?from=a:friend#640`, IN = LINK.split('#')[0]; // a link as people follow them, and that as Chrome has it; Safari has SITE alone
const STEPS = [ // as Chrome, Safari (tried in WebKit, 1 Jan 2027) and Firefox write them
  [`TypeError: a secret\n    at Array.map (<anonymous>)\n    at Object.onAir (${IN}:1834:52)\n    at ${IN}:20:1`, 'TypeError at 1834:52 in onAir'], [`TypeError: a secret\n    at async fetchPart (${IN}:903:11)`, 'TypeError at 903:11 in fetchPart'],
  [`TypeError: a secret\n    at HTMLButtonElement.<anonymous> (${IN}:3001:9)`, 'TypeError at 3001:9'], [`TypeError: a secret\n    at ${IN}:3001:9`, 'TypeError at 3001:9'], [`map@[native code]\nonAir@${SITE}:1834:52\n@${SITE}:20:1`, 'TypeError at 1834:52 in onAir'],
  [`global code@${SITE}:520:3`, 'TypeError at 520:3'], [`@${SITE}:520:3`, 'TypeError at 520:3'], [`onAir@${LINK}:1834:52`, 'TypeError at 1834:52 in onAir'], [`onAir/<@${IN}:1834:52\nasync*tick@${IN}:20:1`, 'TypeError at 1834:52 in onAir'], [`async*tick@${IN}:2000:1`, 'TypeError at 2000:1 in tick'],
  [`x@webkit-masked-url://hidden/:1:2`, undefined], [`x@${SITE}sw.js:30:2`, undefined], [`TypeError: a secret\n    at eval (eval at onAir (${IN}:1834:52), <anonymous>:1:1)`, undefined], [`TypeError: a secret\n    at chrome-extension://abcdef/content.js:10:5`, undefined], [`TypeError: a secret\n    at <anonymous>:1:7`, undefined], [`f@${IN}:1:99`, undefined]];

(async () => {
  const server = http.createServer(pages(DIST)).listen(0), local = `http://localhost:${server.address().port}/`;
  const browser = noPopups(await pw.chromium.launch({ executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome', args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio', '--disable-blink-features=AutomationControlled', '--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE localhost'] }));
  // A radio of its own for each check, in a browser that looks like a listener's, with every report it sends. answer: what's
  // given for an address, if it isn't the site's own file or a minute of silence from the Archive; gone: no program to report to.
  async function radio({ answer = () => null, ua = WINDOWS, gone = false, clock = false } = {}) {
    const ctx = await browser.newContext({ serviceWorkers: 'block', userAgent: ua }), page = await ctx.newPage(), r = { ctx, page, sent: [], wrong: [] };
    if (clock) await page.clock.install();
    await ctx.addInitScript(() => addEventListener('securitypolicyviolation', (e) => console.error(`refused: ${e.effectiveDirective} ${e.blockedURI}`), true));
    await ctx.route(/^https:\/\//, async (q) => {
      const req = q.request(), u = new URL(req.url()), own = await answer(u);
      if (/workers\.dev$/.test(u.hostname)) {
        if (req.method() === 'POST') r.sent.push({ to: u.href, head: await req.allHeaders(), ...JSON.parse(req.postData()) });
        return gone ? q.abort() : q.fulfill({ status: 204, headers: { 'access-control-allow-origin': new URL(SITE).origin } });
      }
      if (own) return own.status === 0 ? q.abort() : own.status ? q.fulfill(own) : undefined; // 0: no connection; no status: no answer yet
      if (/archive\.org$/.test(u.hostname)) return /metadata/.test(u.pathname) ? q.fulfill({ status: 200, body: '{}' }) : q.fulfill({ status: 200, contentType: 'audio/wav', body: SILENCE });
      const f = /cloudflareinsights/.test(u.hostname) ? null : fileAt(DIST, u.pathname === '/' ? '/index.html' : u.pathname);
      return f ? q.fulfill({ status: 200, contentType: TYPES[path.extname(f)], body: fs.readFileSync(f) }) : q.abort();
    });
    page.on('console', (m) => { if (m.type() === 'error' && /refused|Content Security/.test(m.text())) r.wrong.push(m.text()); });
    r.open = async (at = SITE) => { await page.goto(at); await page.waitForFunction(() => window.SKY); };
    r.on = async (key) => { await page.evaluate((k) => { const S = window.SKY.STATIONS.find((x) => x.key === k); window.SKY.R.band = S.band; window.SKY.R.f[S.band] = S.f; window.SKY.power(true); }, key); await page.waitForFunction((k) => window.SKY.TUNED && window.SKY.TUNED.key === k, key, { timeout: 8000 }); };
    r.says = (n, ms = 5000) => until(() => r.sent.length >= n, ms).then(() => r.sent.map((x) => `${x.kind} ${x.what}`.trim()));
    r.trip = (n = 1) => page.evaluate((times) => new Promise((ok) => { for (let i = 0; i < times; i++) setTimeout(() => window.SKY.describe(null, { k: 'a secret' }), 0); setTimeout(ok, 50); }), n); // an error in the page's own script
    return r;
  }
  // The built page with something wrong in it, which its content policy would refuse to run; and the line and column of that.
  const broken = (was, now) => {
    const html = PAGE.replace(/<meta http-equiv="Content-Security-Policy"[^>]*>/, '').replace(was, () => now), i = html.indexOf(now), top = html.slice(0, i).split('\n');
    if (PAGE.split(was).length !== 2) throw new Error(`the page doesn't have ${was} once`);
    return { answer: (u) => u.href === SITE && { status: 200, contentType: 'text/html', body: html }, at: `${top.length}:${top.pop().length + 1}` };
  };
  const ours = (u) => u.href.startsWith(SITE), weeks = (u) => ours(u) && /\/weeks\//.test(u.pathname), sounds = (u) => /archive\.org$/.test(u.hostname) && /download/.test(u.pathname);
  const CHECKS = [], one = (name, go, how) => CHECKS.push({ name, go, how });

  const stops = broken('startPress();', 'null.stop;');
  one('a page that stops before the radio is up says so, and where', async (r) => {
    await r.page.goto(SITE); const said = await r.says(1), [line, col] = stops.at.split(':'); // Chrome counts to the name after the dot
    return said.join() !== `start TypeError at ${line}:${+col + 5}` && bad('said', [said, stops.at]);
  }, stops);
  const unread = broken('startPress();', 'let it be;');
  one("so does one that the browser can't read", async (r) => { await r.page.goto(SITE); const said = await r.says(1); return !(said.length === 1 && said[0].startsWith(`start SyntaxError at ${unread.at.split(':')[0]}:`)) && bad('said', [said, unread.at]); }, unread);
  one("an error in the page's own script says where, once, in no words of its own, and nothing of whose it is", async (r) => {
    await r.open(`${SITE}?from=a-friend`); await r.trip(3); await sleep(300); const said = await r.says(1), [x] = r.sent;
    if (said.length !== 1 || !/^code TypeError at \d+:\d+ in described?$/.test(said[0])) return bad('said', said);
    const { to, head, ...body } = x, [, l, col] = /at (\d+):(\d+)/.exec(x.what), there = PAGE.split('\n')[l - 1].slice(col - 1); // the script's word that failed: a station's name, with no station
    if (to !== AT || Object.keys(body).sort().join() !== 'browser,build,kind,system,what' || body.build !== BUILD.split(' ')[0] || body.browser !== 'Chrome 143' || body.system !== 'Windows' || !/^name\b/.test(there)) return bad('sent', [to, body, there.slice(0, 60)]);
    return (head.cookie || head.referer || /secret|friend/.test(JSON.stringify(x))) && bad('more than it should', x);
  });
  one("another script's error is its own affair", async (r) => { await r.open(); await r.page.evaluate(() => { setTimeout(() => { throw new Error('mine'); }, 0); Promise.reject(new Error('mine, too')); }); await sleep(700); return r.sent.length && bad('said', r.sent); });
  one('no radio a minute after the page opened: that is told, and what it was waiting for', async (r) => {
    await r.page.goto(SITE); await r.page.clock.runFor(50000); if (r.sent.length) return bad('too soon', r.sent);
    await r.page.clock.runFor(15000); const said = await r.says(1); return said.join() !== 'late its schedule' && bad('said', said);
  }, { clock: true, answer: (u) => weeks(u) && {} });
  one("a recording that isn't there is told by its name, after three tries", async (r) => {
    await r.open(); const [key, id, f] = await r.page.evaluate(() => { const { STATIONS, SCH } = window.SKY; for (const S of STATIONS) { const c = SCH.at(S, Date.now() / 1000); if (c.seg.f && c.seg.d - c.off > 60) return [S.key, c.seg.id, c.seg.f]; } return []; }); // on for a minute yet
    await r.on(key); const t = Date.now(), [said] = await r.says(1, 30000); return (said !== `recording ${key} 4 ${id}/${f}` || Date.now() - t < 14000) && bad('said', [said, key, id, f]);
  }, { answer: (u) => sounds(u) && { status: 404, body: '' } });
  one('the Archive out of reach is told once', async (r) => { await r.open(); await r.on('rocket'); const said = await r.says(1, 20000); await sleep(1500); return !(said.join() === 'archive' && r.sent.length === 1) && bad('said', r.sent); }, { answer: (u) => /archive\.org$/.test(u.hostname) && { status: 0 } });
  one("a browser that won't make a sound is told of", async (r) => { await r.ctx.addInitScript(() => { window.AudioContext = function () { throw new DOMException('no', 'NotSupportedError'); }; }); await r.open(); await r.page.evaluate(() => window.SKY.power(true)); const said = await r.says(1); return said.join() !== 'sound start NotSupportedError' && bad('said', said); });
  let lost = '';
  const first = (u) => { if (!ours(u) || !/\/parts\//.test(u.pathname)) return false; lost = lost || u.pathname; return u.pathname === lost; };
  one("a file of the site's own that isn't there is told, by the newest build", async (r) => { await r.page.goto(SITE); const said = await r.says(1); return said.join() !== 'file station' && bad('said', said); }, { answer: (u) => first(u) && { status: 404, body: '' } });
  one('but not by an older one, which a newer has replaced', async (r) => { await r.page.goto(SITE); await sleep(2500); return r.sent.length && bad('said', r.sent); },
    { answer: (u) => (ours(u) && u.pathname === '/version.json' ? { status: 200, contentType: 'application/json', body: '{"build": "fffffff 2099-01-01 00:00Z", "popups": []}' } : ours(u) && /\/parts\//.test(u.pathname) && { status: 404, body: '' }) });
  one("with the program gone the radio's as ever, and a page tells ten things at most", async (r) => {
    await r.open(); await r.trip(); await r.page.evaluate(() => { for (let i = 0; i < 20; i++) window.FAULT('sound', `silence ${i}`); }); await r.on('rocket'); await sleep(300);
    return r.sent.length !== 10 && bad('sent', r.sent.map((x) => x.what));
  }, { gone: true });
  one('a preview tells its own program', async (r) => { await r.open(`${SITE}preview.html`); await r.trip(); await r.says(1); return !(r.sent.length === 1 && r.sent[0].to === AT.replace('.', '-preview.')) && bad('sent', r.sent); });
  for (const [who, at, ua] of [['a copy of the site on this computer', local], ['one that plays another day', `${SITE}?debug=1&days=3`], ["a search engine's reader", SITE, `${ANDROID.replace('143.0.0.0', '143.0.7499.40')} (compatible; Googlebot/2.1; +http://www.google.com/bot.html)`]]) one(`${who} tells nobody`, async (r) => { await r.open(at); await r.trip(); await sleep(500); return r.sent.length && bad('sent', r.sent); }, { ua: ua || WINDOWS });

  const named = NAMES.map(([ua, b, s, touch]) => [alone(ua, { touch }), b, s]).filter(([x, b, s]) => x.browser !== b || x.system !== s);
  const placed = STEPS.map(([stack, what]) => [alone(SAFARI, { stack, at: LINK }).what, what]).filter(([x, what]) => x !== what);
  const near = [[3000, 'TypeError at 3000:7'], [1, undefined], [0, undefined]].map(([line, what]) => [alone(SAFARI, { error: true, line }).what, what]).filter(([x, what]) => x !== what);
  const all = AT ? [{ name: 'each browser and system goes by its name', why: named.length && bad('not', named) }, { name: "where an error came from is read from each browser's way of writing it", why: (placed.length || near.length) && bad('not', [placed, near]) }, ...CHECKS] : []; // no address in src/site.json: no reports
  let next = 0;
  await Promise.all([0, 1, 2, 3, 4].map(async () => {
    while (next < all.length) {
      const c = all[next++]; if (!c.go) continue;
      const r = await radio(c.how);
      try { c.why = await c.go(r) || r.wrong.join('; '); } catch (e) { c.why = String(e).split('\n')[0]; } finally { await r.ctx.close(); }
    }
  }));
  await browser.close(); server.closeAllConnections(); server.close();
  for (const c of all) console.log(`${c.why ? 'FAIL' : 'PASS'}  ${c.name}${c.why ? `\n      ${c.why}` : ''}`);
  const failed = all.filter((c) => c.why).length;
  console.log(failed ? `${failed} of ${all.length} checks of the error reports failed` : all.length ? `all ${all.length} checks of the error reports passed` : 'the site takes no error reports (faults, in src/site.json): nothing to check');
  process.exitCode = failed ? 1 : 0;
})();
