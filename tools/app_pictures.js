// SPDX-License-Identifier: MPL-2.0
// The pictures of the app a phone or a computer shows before it installs it (docs/app.md; screenshots, in
// tools/app.py), taken of the built page in headless Chrome and kept in icons/:
//
//   app-phone.webp      a station on the air, on a phone
//   app-stations.webp   the stations, on a phone
//   app-computer.webp   a station on the air, on a computer
//
//   python3 tools/build.py && node tools/app_pictures.js     (when the page's look has changed; then build again)
//
// They're of the Monday evening of the week the page is on, with silence for the Archive's recordings. python3 has to
// have Pillow, which makes the files (PYTHON=… names another).
const { execFileSync } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');
let pw;
try { pw = require('playwright-core'); } catch (e) { pw = require('playwright'); }
const noPopups = require('./no_popups.js');

const ROOT = path.join(__dirname, '..'), DIST = path.join(ROOT, 'dist'), TMP = fs.mkdtempSync(path.join(os.tmpdir(), 'pictures-'));
const PHONE = { viewport: { width: 393, height: 830 }, deviceScaleFactor: 2, hasTouch: true, isMobile: true }, COMPUTER = { viewport: { width: 1280, height: 800 }, deviceScaleFactor: 1.5 };
const PICTURES = [['app-phone', PHONE, 'whodunit'], ['app-stations', PHONE, 'whodunit', '#logh'], ['app-computer', COMPUTER, 'rocket']];
const SILENCE = (() => { const n = 8000 * 60, b = Buffer.alloc(44 + n * 2); b.write('RIFF', 0); b.writeUInt32LE(36 + n * 2, 4); b.write('WAVEfmt ', 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22); b.writeUInt32LE(8000, 24); b.writeUInt32LE(16000, 28); b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write('data', 36); b.writeUInt32LE(n * 2, 40); return b; })();
const TYPES = { '.html': 'text/html', '.json': 'application/json', '.woff2': 'font/woff2', '.svg': 'image/svg+xml', '.webp': 'image/webp', '.mp3': 'audio/mpeg' };

(async () => {
  const week = JSON.parse(fs.readFileSync(path.join(DIST, 'index.html'), 'utf8').split('<script id="catalog" type="application/json">')[1].split('</script>')[0])[0].from;
  const browser = noPopups(await pw.chromium.launch({ executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome', args: ['--autoplay-policy=no-user-gesture-required', '--enable-unsafe-swiftshader', '--mute-audio'] }));
  for (const [name, device, key, at] of PICTURES) {
    const ctx = await browser.newContext({ ...device, timezoneId: 'America/New_York' });
    // The poster is the live one, as on a computer with a graphics chip: the page is kept from seeing that this one has none.
    await ctx.addInitScript(() => { for (const G of [WebGLRenderingContext, WebGL2RenderingContext]) { const ask = G.prototype.getParameter; G.prototype.getParameter = function (x) { const v = ask.call(this, x); return typeof v === 'string' ? v.replace(/SwiftShader/g, 'graphics') : v; }; } });
    await ctx.route('http://nd.test/**', (r) => { const p = new URL(r.request().url()).pathname, f = path.join(DIST, p === '/' ? 'index.html' : p); return fs.existsSync(f) ? r.fulfill({ status: 200, contentType: TYPES[path.extname(f)] || 'application/octet-stream', body: fs.readFileSync(f) }) : r.fulfill({ status: 404, body: '' }); });
    await ctx.route(/^https:\/\/archive\.org\//, (r) => r.fulfill(/\/download\//.test(r.request().url()) ? { status: 200, contentType: 'audio/wav', body: SILENCE } : { status: 200, body: '{}' }));
    const page = await ctx.newPage();
    await page.goto(`http://nd.test/?debug=1&at=${week}T20:12:00-05:00`);
    await page.waitForFunction(() => window.SKY);
    await page.evaluate((k) => { document.querySelector('#dbg').remove(); document.body.classList.remove('has-dbg'); const S = window.SKY.STATIONS.find((x) => x.key === k); window.SKY.power(true); window.SKY.sweepTo(S.band, S.f, 1); }, key);
    await page.waitForTimeout(4000);
    if (at) await page.evaluate((s) => window.scrollTo({ top: document.querySelector(s).getBoundingClientRect().top + scrollY - 24, behavior: 'instant' }), at);
    await page.waitForTimeout(1500);
    await page.screenshot({ path: path.join(TMP, name + '.png') });
    await ctx.close();
  }
  await browser.close();
  execFileSync(process.env.PYTHON || 'python3', ['-c', 'import pathlib, sys; from PIL import Image\nfor p in sorted(pathlib.Path(sys.argv[1]).glob("*.png")):\n    im, out = Image.open(p).convert("RGB"), pathlib.Path(sys.argv[2]) / f"{p.stem}.webp"\n    im.save(out, quality=82, method=6)\n    print(f"icons/{out.name}: {im.width} x {im.height}, {out.stat().st_size} bytes")', TMP, path.join(ROOT, 'icons')], { stdio: 'inherit' });
  fs.rmSync(TMP, { recursive: true });
})().catch((e) => { console.error(e); process.exit(1); });
