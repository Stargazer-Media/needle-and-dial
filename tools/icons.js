// SPDX-License-Identifier: MPL-2.0
// The pictures that are lettered (audit C5), drawn in headless Chrome into icons/ in the posters' inks and type
// (DESIGN.md), and the icon for a browser that wants an .ico:
//
//   favicon.ico            icon.svg at 16, 32 and 48 px (the other browsers take icon.svg itself)
//   share.jpg              1200 × 630, the picture a shared link shows: the site's name over a street of five stations' buildings,
//                          the logo's standing over it
//   stations/KEY.jpg       512 px, square (a JPEG, a third a PNG's weight): a station's picture for the phone's lock screen and the media controls
//                          (setMediaSession), its poster: its call letters, its frequency and name, and the needle on
//                          its spot on its band's dial (src/stations.json; Matt picked these four on 9 Dec 2026)
//
//   node tools/icons.js      (again after changing icon.svg, the logo, a card or a station's poster; then python3 tools/build.py)
//
// tools/logo.py and tools/posters.py print the pictures under the lettering, so python3 has to have numpy, Pillow and scipy
// (PYTHON=… names another). The logo as an icon, for a phone and for the installed app, is tools/logo.py's alone.
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFileSync } = require('child_process');
let pw;
try { pw = require('playwright-core'); } catch (e) { pw = require('playwright'); }

const ROOT = path.join(__dirname, '..'), OUT = path.join(ROOT, 'icons'), SHEETS = fs.mkdtempSync(path.join(os.tmpdir(), 'sheets-'));
const data = (type, ...f) => `data:${type};base64,${fs.readFileSync(path.join(...f)).toString('base64')}`;
const { stations: STATIONS, print: { paper: PAPER } } = JSON.parse(fs.readFileSync(path.join(ROOT, 'src', 'stations.json'), 'utf8'));
const LINKS = process.argv.includes('--links');
const SITE = JSON.parse(fs.readFileSync(path.join(ROOT, 'src', 'site.json'), 'utf8')).url;
const KEY = '#2a191c', NEEDLE = '#b3301f'; // the plain key ink and the needle's red, as on the page (src/index.template.html)
const TYPE = `@font-face{font-family:Archivo;font-weight:400 900;font-stretch:75% 125%;src:url(${data('font/woff2', ROOT, 'fonts', 'archivo-latin.woff2')}) format('woff2')}
*{box-sizing:border-box}html,body{margin:0;overflow:hidden}body{position:relative;font-family:Archivo}
body::after{content:"";position:absolute;inset:0;background:url(${data('image/webp', ROOT, 'posters', 'grain.webp')})}`; // the stock's grain, over all of it
// A station's call letters, in the ink that leads its poster, as a mask of their outline: where and how is the style's.
const call = (S) => `background:${S.inks[S.lead || 1]};-webkit-mask-image:url(${data('image/svg+xml', ROOT, 'posters', S.key + '-call.svg')})`;
// The needle, as on the page: a ring standing clear above the strip, r px across to its edge, over a line down to the bottom.
const needle = (x, y, r, w) => `<svg class="needle" width="100%" height="100%"><path d="M${x} ${y}v999" stroke="${NEEDLE}" stroke-width="${w}"/><circle cx="${x}" cy="${y}" r="${r - w / 2}" fill="${PAPER}" stroke="${NEEDLE}" stroke-width="${w}"/></svg>`;
// The bands as the dial draws them (RANGE in src/page/03-dial-memory.js, and the narrow dial's figures).
const BAND = {
  AM: { range: [530, 1700], marks: [600, 800, 1000, 1200, 1400, 1600], fig: String, minor: 50 },
  FM: { range: [87.5, 108], marks: [88, 92, 96, 100, 104, 108], fig: String, minor: 1 },
  SW: { range: [5800, 10000], marks: [6000, 7000, 8000, 9000, 10000], fig: (f) => String(f / 1000), minor: 250 },
};
const fLabel = (S) => (S.band === 'AM' ? [S.f, 'AM'] : S.band === 'SW' ? [(S.f / 1000).toFixed(3), 'MHz'] : [S.f.toFixed(1), 'FM']);
const esc = (t) => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;');
// A station's strip of dial, along the foot of its picture, w px across and k times the lock screen's size, with the needle on
// its frequency (over a figure, the figure goes).
function strip(S, w, h, k) {
  const B = BAND[S.band], [a, b] = B.range, x = (f) => 86 * k + (f - a) / (b - a) * (w - 114 * k), at = x(S.f), ink = S.inks[3], n = (v) => +v.toFixed(1);
  const ticks = [];
  for (let f = Math.ceil(a / B.minor) * B.minor; f <= b + 1e-9; f += B.minor) {
    const major = B.marks.some((m) => Math.abs(m - f) < B.minor / 2);
    ticks.push(`<path d="M${x(f).toFixed(1)} 0v${n((major ? 20 : 11) * k)}" stroke="${ink}" stroke-width="${n((major ? 3.5 : 1.8) * k)}"/>`);
  }
  const figs = B.marks.filter((m) => Math.abs(x(m) - at) > 27 * k).map((m) => `<text x="${x(m).toFixed(1)}" y="${n(52 * k)}" text-anchor="middle">${B.fig(m)}</text>`).join('');
  return `<style>.strip{position:absolute;inset:auto 0 0;height:${n(78 * k)}px;background:${PAPER}}.strip svg{display:block;font:700 ${n(21 * k)}px Archivo;fill:${ink}}.strip b{position:absolute;left:${n(24 * k)}px;top:${n(29 * k)}px;color:${ink};font-weight:900;font-stretch:112%;font-size:${n(24 * k)}px;line-height:1;letter-spacing:-.02em}
.needle{position:absolute;inset:0}</style>
<div class="strip"><svg width="${w}" height="${n(78 * k)}">${ticks.join('')}${figs}</svg><b>${S.band}</b></div>
${needle(at.toFixed(1), n(h - 95 * k), 18 * k, 8 * k)}`;
}
const nameOf = (S) => esc(S.name === S.call ? S.tag : S.name);
// A station's picture: its poster, square. Its call letters across the top, its frequency and name beside its picture,
// and its band's strip of dial along the bottom.
function stationCard(S) {
  const [num, unit] = fLabel(S);
  return `<!doctype html><meta charset="utf-8"><style>${TYPE}
body{width:512px;height:512px;color:${S.inks[3]};background:url(${data('image/png', SHEETS, S.key + '.png')})}
.call{position:absolute;left:28px;top:28px;width:456px;height:112px;${call(S)};-webkit-mask-repeat:no-repeat;-webkit-mask-size:contain}
.say{position:absolute;left:28px;bottom:122px;width:180px;font-weight:700;font-size:27px;line-height:1.08;letter-spacing:-.02em}
.say b{display:block;width:max-content;font-weight:900;font-stretch:118%;font-size:${String(num).length > 4 ? 48 : 58}px;line-height:.95;letter-spacing:-.045em}.say i{display:block;margin-bottom:8px;font-style:normal;font-weight:800}
</style>
<div class="call"></div>
<div class="say"><b>${num}</b><i>${unit}</i><span class="name">${nameOf(S)}</span></div>
${strip(S, 512, 512, 1)}`;
}
// The picture a link to a station shows (its address, tools/site_pages.py): its poster again, wide, with what's on it and
// where it is. Where two share a frequency by the sun, each has its half, the day's first.
const address = (S) => `${SITE.replace(/^https:..|.$/g, '')}/<b>${S.f}</b>`;
function wideCard(S) {
  const [num, unit] = fLabel(S);
  return `<!doctype html><meta charset="utf-8"><style>${TYPE}
body{width:1200px;height:630px;color:${S.inks[3]};background:url(${data('image/png', SHEETS, S.key + '-wide.png')})}
.call{position:absolute;left:56px;top:50px;width:560px;height:${S.free ? 170 : 136}px;${call(S)};-webkit-mask-repeat:no-repeat;-webkit-mask-size:contain}
.say{position:absolute;left:56px;top:${S.free ? 240 : 197}px;width:600px;letter-spacing:-.02em}.say>*{display:block}
.num{font-weight:900;font-stretch:118%;font-size:78px;line-height:1;letter-spacing:-.045em}.num i{font-style:normal;font-size:.62em}
.name{margin:14px 0 6px;font-weight:900;font-stretch:112%;font-size:46px;line-height:1.05;letter-spacing:-.03em}.fmt{font-weight:600;font-size:30px;line-height:1.2;text-wrap:balance}
.at{position:absolute;left:56px;bottom:162px;font-weight:600;font-size:30px;line-height:1;letter-spacing:-.01em}.at b{font-weight:900}
</style>
<div class="call"></div>
<div class="say">${S.free ? '' : `<span class="num">${num} <i>${unit}</i></span>`}<span class="name">${nameOf(S)}</span><span class="fmt">${esc(S.fmt.replace(/, 1898–{last}/, ''))}</span></div>
<div class="at">${address(S)}</div>
${strip(S, 1200, 630, 1.3)}`;
}
function halvesCard(pair) {
  const S = pair[0], [num, unit] = fLabel(S);
  const half = (T, i) => { const night = T.sun === 'night'; return `<div class="half" style="left:${i * 600}px;color:${night ? T.inks[0] : T.inks[3]};background:url(${data('image/png', SHEETS, T.key + '-half.png')})"><i class="call" style="${call(T)}${night ? `;background:${T.inks[0]}` : ''}"></i><b>${nameOf(T)}</b><span>${night ? 'After dark' : 'Sunrise to sunset'}</span></div>`; };
  return `<!doctype html><meta charset="utf-8"><style>${TYPE}
body{width:1200px;height:630px}
.half{position:absolute;top:0;width:600px;height:630px;padding:44px 48px;font-size:28px;font-weight:600;line-height:1.2;letter-spacing:-.02em}.half .call{display:block;width:250px;height:64px;margin-bottom:14px;-webkit-mask-repeat:no-repeat;-webkit-mask-size:contain}.half b{display:block;font-weight:900;font-stretch:112%;font-size:34px}
.plate{position:absolute;left:600px;top:262px;transform:translateX(-50%);padding:16px 26px 18px;background:${PAPER};color:${S.inks[3]};text-align:center;white-space:nowrap;font-size:26px;font-weight:600;line-height:1}
.plate .num{display:block;margin-bottom:8px;font-weight:900;font-stretch:118%;font-size:92px;line-height:.9;letter-spacing:-.045em}.plate .num i{font-style:normal;font-size:.5em}.plate b{font-weight:900}
</style>
${pair.map(half).join('')}
<div class="plate"><span class="num">${num} <i>${unit}</i></span>${address(S)}</div>
${strip(S, 1200, 630, 1.3)}`;
}
// The picture a shared link shows: the name and what the site is, over the street (tools/logo.py).
const card = () => `<!doctype html><meta charset="utf-8"><style>${TYPE}
body{width:1200px;height:630px;color:${KEY};background:url(${data('image/png', SHEETS, 'share.png')})}
h1{position:absolute;left:44px;top:34px;margin:0;font-weight:900;font-stretch:125%;font-size:150px;line-height:.86;letter-spacing:-.055em}
p{position:absolute;left:52px;top:306px;margin:0;font-weight:700;font-size:37px;line-height:1.2;letter-spacing:-.015em}
</style>
<h1>Needle<br>&amp; Dial</h1><p>Radio from the Internet Archive</p>`;

// An .ico holding PNGs, each [the image, its px] (the format every browser since 2007 reads): its directory, then the images.
function ico(images) {
  const head = Buffer.alloc(6 + 16 * images.length);
  let at = head.length;
  head.writeUInt16LE(1, 2); head.writeUInt16LE(images.length, 4); // an icon, and how many images
  images.forEach(([png, px], i) => {
    const o = 6 + 16 * i;
    head.writeUInt8(px, o); head.writeUInt8(px, o + 1);
    head.writeUInt16LE(1, o + 4); head.writeUInt16LE(32, o + 6); head.writeUInt32LE(png.length, o + 8); head.writeUInt32LE(at, o + 12);
    at += png.length;
  });
  return Buffer.concat([head, ...images.map(([png]) => png)]);
}

(async () => {
  const python = (...a) => execFileSync(process.env.PYTHON || 'python3', a, { stdio: 'inherit' });
  python(path.join(__dirname, 'posters.py'), '--sheets', SHEETS);
  if (!LINKS) python(path.join(__dirname, 'logo.py'), '--share', path.join(SHEETS, 'share.png'));
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome' });
  const page = await browser.newPage({ deviceScaleFactor: 1 });
  async function shot(html, w, h, transparent, jpeg) {
    await page.setViewportSize({ width: w, height: h });
    await page.setContent(html, { waitUntil: 'load' });
    await page.evaluate(() => document.fonts.ready);
    return page.screenshot(jpeg ? { type: 'jpeg', quality: jpeg } : { type: 'png', omitBackground: !!transparent });
  }
  const made = [], write = (f, data) => { fs.mkdirSync(path.dirname(path.join(OUT, f)), { recursive: true }); fs.writeFileSync(path.join(OUT, f), data); made.push(f); };
  if (!LINKS) {
    const svg = fs.readFileSync(path.join(OUT, 'icon.svg'), 'utf8'), tabs = [];
    for (const px of [16, 32, 48]) tabs.push([await shot(`<!doctype html><style>html,body{margin:0;background:transparent}svg{display:block;width:${px}px;height:${px}px}</style>${svg}`, px, px, true), px]);
    write('favicon.ico', ico(tabs));
    write('share.jpg', await shot(card(), 1200, 630, false, 88)); // under 300 KB: some apps show no picture over that
    for (const S of STATIONS) {
      const jpg = await shot(stationCard(S), 512, 512, false, 90);
      // the name has two lines beside the picture: a longer one than The Taper's Section would run into it
      const over = await page.evaluate(() => { const r = document.querySelector('.name').getBoundingClientRect(); return r.width > 182 || r.height > 64; });
      if (over) throw new Error(`${S.key}: its name is too long for the card`);
      write(`stations/${S.key}.jpg`, jpg);
    }
  }
  for (const f of new Set(STATIONS.map((S) => S.f))) {
    const on = STATIONS.filter((S) => S.f === f).sort((a, b) => (a.sun === 'night') - (b.sun === 'night'));
    const jpg = await shot(on.length > 1 ? halvesCard(on) : wideCard(on[0]), 1200, 630, false, 86);
    const over = await page.evaluate(() => { const at = document.querySelector('.at'), say = document.querySelector('.say'); return at && say.getBoundingClientRect().bottom > at.getBoundingClientRect().top - 12; });
    if (over) throw new Error(`${on[0].key}: what's on it runs into its address on the picture for a link`);
    write(`links/${f}.jpg`, jpg);
  }
  await browser.close();
  fs.rmSync(SHEETS, { recursive: true });
  for (const f of made) console.log(`icons/${f}: ${fs.statSync(path.join(OUT, f)).size} bytes`);
})().catch((e) => { console.error(e); process.exit(1); });
