// SPDX-License-Identifier: MPL-2.0
// The visit counter (src/count.js, docs/runbook.md "Counting visits"), on the built site in headless Chrome: node tools/test_count.js
// (build first with tools/build.py)
//
// The live site's address is answered from dist/, and Cloudflare's by a script that does here what Cloudflare says its own
// does: reads its settings off its own element, and sends the page's address and where the visitor came from. So nothing
// leaves this machine. It checks that each page of the site counts a visit once it has loaded, and its policy lets it; that
// one by a station's address keeps where it came from; that a page loaded again, a preview, a test's copy and somebody
// else's count nothing; and that the radio starts as ever with Cloudflare blocked, or never answering.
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
const { url: SITE, analytics: TOKEN } = JSON.parse(fs.readFileSync(path.join(ROOT, 'src', 'site.json'), 'utf8'));
const FROM = 'https://friends.test/a/post', ELSEWHERE = 'https://somebody-else.test/';
const STAND_IN = `const s = document.querySelector('script[data-cf-beacon]'), c = JSON.parse(s.getAttribute('data-cf-beacon'));
fetch('https://cloudflareinsights.com/cdn-cgi/rum', { method: 'POST', keepalive: true, body: JSON.stringify({ ...c, at: location.href, from: document.referrer, state: document.readyState }) });`;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const server = http.createServer(pages(DIST)).listen(0), local = `http://localhost:${server.address().port}/`;
  const browser = noPopups(await pw.chromium.launch({ executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome', args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio', '--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE localhost'] }));
  // A browser of its own for each check: what was asked of Cloudflare, each visit as it was sent, and what the pages' policies
  // refused. cloudflare: 'up', 'blocked', or 'silent', which never answers.
  async function visitor(cloudflare = 'up') {
    const ctx = await browser.newContext(), seen = { asked: 0, visits: [], wrong: [], ctx };
    await ctx.addInitScript(() => addEventListener('securitypolicyviolation', (e) => console.error(`refused: ${e.effectiveDirective} ${e.blockedURI}`), true));
    await ctx.route(/^https:\/\//, async (r) => {
      const u = new URL(r.request().url());
      if (/cloudflareinsights\.com$/.test(u.hostname)) {
        if (u.hostname.startsWith('static.')) seen.asked++;
        if (cloudflare === 'blocked') return r.abort();
        if (cloudflare === 'silent') return undefined;
        if (u.hostname.startsWith('static.')) return r.fulfill({ status: 200, contentType: 'text/javascript', headers: { 'access-control-allow-origin': '*' }, body: STAND_IN });
        seen.visits.push(JSON.parse(r.request().postData())); return r.fulfill({ status: 204, headers: { 'access-control-allow-origin': '*' } });
      }
      if (FROM.startsWith(u.origin)) return r.fulfill({ status: 200, contentType: 'text/html', headers: { 'referrer-policy': 'unsafe-url' }, body: `<a href="${SITE}640">a post</a>` });
      if (/archive\.org$/.test(u.hostname)) return r.fulfill({ status: 200, body: '{}' });
      const f = fileAt(DIST, u.pathname === '/' ? '/index.html' : u.pathname);
      return f ? r.fulfill({ status: 200, contentType: TYPES[path.extname(f)], body: fs.readFileSync(f) }) : r.fulfill({ status: 404, contentType: 'text/html', body: fs.readFileSync(path.join(DIST, '404.html')) });
    });
    seen.page = await ctx.newPage();
    seen.page.on('pageerror', (e) => seen.wrong.push(String(e)));
    seen.page.on('console', (m) => { if (m.type() === 'error' && /refused|Content Security/.test(m.text())) seen.wrong.push(m.text()); });
    return seen;
  }
  // Each check, and what it does with a visitor of its own; it returns whether all is well. came waits for the visits to get
  // there, as many as it's told, and then a little longer, for one too many.
  const CHECKS = [], one = (name, go, cloudflare) => CHECKS.push({ name, go, cloudflare });
  const came = async (v, n = 1) => { for (const t = Date.now(); v.visits.length < n && Date.now() - t < 10000;) await sleep(50); await sleep(400); return v.visits.length === n; };
  const right = ({ token, spa, state, at, from }, where, by = '') => token === TOKEN && spa === false && state === 'complete' && at === where && from === by;

  for (const p of ['', 'about', 'updates', 'stations', 'app', 'privacy', 'terms-of-use', 'press', 'nothing/here']) one(`/${p} counts a visit, once it has loaded`, async (v) => { await v.page.goto(SITE + p); return await came(v) && right(v.visits[0], SITE + p); });
  one("a visit by a station's address counts once, with where it came from, and leaves no note behind", async (v) => {
    await v.page.goto(FROM); await v.page.click('a'); await v.page.waitForFunction(() => window.SKY);
    if (!await came(v)) return false;
    const [visit] = v.visits; visit.at = visit.at.split('#')[0]; // the radio takes its station out of the address as it starts, which can be after the visit's counted
    return right(visit, SITE, FROM) && await v.page.evaluate(() => !sessionStorage.length || !Object.keys(sessionStorage).some((k) => /from/.test(k)));
  });
  one('a page loaded again, as one left open does at a new build, counts nothing more', async (v) => { await v.page.goto(SITE); const first = await came(v); await v.page.reload(); await sleep(600); return first && v.asked === 1 && v.visits.length === 1; });
  one("neither does a copy of the site on this computer, or at somebody else's address", async (v) => { for (const at of [local, ELSEWHERE]) for (const p of ['', 'about']) { await v.page.goto(at + p); await sleep(300); } return !v.asked; });
  one("nor the build's other copies of the radio, at the site's own address", async (v) => { await v.page.goto(`${SITE}preview.html`); await v.page.waitForFunction(() => window.SKY); await sleep(600); return !v.asked; });
  for (const cloudflare of ['blocked', 'silent']) one(`with Cloudflare ${cloudflare}, the page loads and the radio tunes in as ever`, async (v) => {
    await v.page.goto(SITE); await v.page.waitForFunction(() => window.SKY);
    await v.page.evaluate(() => { window.SKY.power(true); const S = window.SKY.STATIONS.find((x) => x.key === 'rocket'); window.SKY.sweepTo(S.band, S.f, 1); });
    await v.page.waitForFunction(() => window.SKY.TUNED && window.SKY.TUNED.key === 'rocket', null, { timeout: 8000 });
    return v.asked === 1 && !v.visits.length;
  }, cloudflare);

  // Three at a time, printed in order.
  let next = 0;
  const all = TOKEN ? CHECKS : []; // no token in src/site.json: the site counts nothing
  await Promise.all([0, 1, 2].map(async () => {
    while (next < all.length) {
      const c = all[next++], v = await visitor(c.cloudflare);
      try { c.ok = await c.go(v) && !v.wrong.length; } catch (e) { v.wrong.push(String(e).split('\n')[0]); } finally { await v.ctx.close(); }
      c.seen = { asked: v.asked, visits: v.visits, wrong: v.wrong };
    }
  }));
  await browser.close(); server.closeAllConnections(); server.close();
  for (const c of all) console.log(`${c.ok ? 'PASS' : 'FAIL'}  ${c.name}${c.ok ? '' : `\n      ${JSON.stringify(c.seen)}`}`);
  const failed = all.filter((c) => !c.ok).length;
  console.log(failed ? `${failed} of ${all.length} checks of the visit counter failed` : all.length ? `all ${all.length} checks of the visit counter passed` : 'the site has no visit counter (analytics, in src/site.json): nothing to check');
  process.exitCode = failed ? 1 : 0;
})();
