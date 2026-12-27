// SPDX-License-Identifier: MPL-2.0
// The site's icons and its link preview's picture (audit C5), drawn in headless Chrome into icons/ from icons/icon.svg
// and the two cards below, in the posters' inks and type (DESIGN.md).
//
//   favicon.ico            32 px, for browsers that ask for an .ico (the others take icon.svg itself)
//   apple-touch-icon.png   180 px, square: a phone rounds its corners
//   app-192.png, app-512.png   the icon of the site put on a device as an app (docs/app.md)
//   app-mask.png           the same for Android, 512 px, which cuts an icon to a shape of its own: drawn smaller, so that nothing
//                          is lost but the ends of the strip
//   og.png                 1200 × 630, the picture a shared link shows: the site's name over the dial, and five stations' posters
//                          under it, whole
//   stations/KEY.jpg       512 px, square (a JPEG, a third a PNG's weight): a station's picture for the phone's lock screen and the media controls
//                          (setMediaSession), its poster: its call letters, its frequency and name, and the needle on
//                          its spot on its band's dial (src/stations.json; Matt picked these four on 9 Dec 2026)
//
//   node tools/icons.js      (again after changing icon.svg, a card or a station's poster; then python3 tools/build.py)
//
// tools/posters.py prints the pictures under the lettering, so python3 has to have numpy and Pillow (PYTHON=… names another).
const fs = require('fs');
const os = require('os');
const path = require('path');
const { execFileSync } = require('child_process');
let pw;
try { pw = require('playwright-core'); } catch (e) { pw = require('playwright'); }

const ROOT = path.join(__dirname, '..'), OUT = path.join(ROOT, 'icons'), SHEETS = fs.mkdtempSync(path.join(os.tmpdir(), 'sheets-'));
const data = (type, ...f) => `data:${type};base64,${fs.readFileSync(path.join(...f)).toString('base64')}`;
const { stations: STATIONS, print: { paper: PAPER } } = JSON.parse(fs.readFileSync(path.join(ROOT, 'src', 'stations.json'), 'utf8'));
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
// A station's picture: its poster, square. Its call letters across the top, its frequency and name beside its picture,
// and its band's strip of dial along the bottom with the needle on its frequency (over a figure, the figure goes).
function stationCard(S) {
  const B = BAND[S.band], [a, b] = B.range, x = (f) => 86 + (f - a) / (b - a) * 398, at = x(S.f), ink = S.inks[3], [num, unit] = fLabel(S);
  const ticks = [];
  for (let f = Math.ceil(a / B.minor) * B.minor; f <= b + 1e-9; f += B.minor) {
    const major = B.marks.some((m) => Math.abs(m - f) < B.minor / 2);
    ticks.push(`<path d="M${x(f).toFixed(1)} 0v${major ? 20 : 11}" stroke="${ink}" stroke-width="${major ? 3.5 : 1.8}"/>`);
  }
  const figs = B.marks.filter((m) => Math.abs(x(m) - at) > 27).map((m) => `<text x="${x(m).toFixed(1)}" y="52" text-anchor="middle">${B.fig(m)}</text>`).join('');
  return `<!doctype html><meta charset="utf-8"><style>${TYPE}
body{width:512px;height:512px;color:${ink};background:url(${data('image/png', SHEETS, S.key + '.png')})}
.call{position:absolute;left:28px;top:28px;width:456px;height:112px;${call(S)};-webkit-mask-repeat:no-repeat;-webkit-mask-size:contain}
.say{position:absolute;left:28px;bottom:122px;width:180px;font-weight:700;font-size:27px;line-height:1.08;letter-spacing:-.02em}
.say b{display:block;width:max-content;font-weight:900;font-stretch:118%;font-size:${String(num).length > 4 ? 48 : 58}px;line-height:.95;letter-spacing:-.045em}.say i{display:block;margin-bottom:8px;font-style:normal;font-weight:800}
.strip{position:absolute;inset:auto 0 0;height:78px;background:${PAPER}}.strip svg{display:block;font:700 21px Archivo;fill:${ink}}.strip b{position:absolute;left:24px;top:29px;font-weight:900;font-stretch:112%;font-size:24px;line-height:1;letter-spacing:-.02em}
.needle{position:absolute;inset:0}
</style>
<div class="call"></div>
<div class="say"><b>${num}</b><i>${unit}</i><span class="name">${esc(S.name === S.call ? S.tag : S.name)}</span></div>
<div class="strip"><svg width="512" height="78">${ticks.join('')}${figs}</svg><b>${S.band}</b></div>
${needle(at.toFixed(1), 417, 18, 8)}`;
}
// The share picture: the name, the dial, and under it five stations' posters edge to edge.
const FIVE = ['whodunit', 'rocket', 'midnight', 'laugh', 'jukebox'].map((k) => STATIONS.find((S) => S.key === k));
const card = () => `<!doctype html><meta charset="utf-8"><style>${TYPE}
body{width:1200px;height:630px;color:${KEY};background:${PAPER}}
h1{position:absolute;left:49px;top:30px;margin:0;font-weight:900;font-stretch:125%;font-size:138px;line-height:1;letter-spacing:-.055em;white-space:nowrap}
p{position:absolute;left:57px;top:180px;margin:0;font-weight:600;font-size:41px;line-height:1.2;letter-spacing:-.015em}
.ticks{position:absolute;left:0;top:282px}.row{position:absolute;left:0;bottom:0;display:flex}.row div{position:relative;width:240px;height:316px}
.row b{position:absolute;left:14px;top:20px;width:212px;height:72px;-webkit-mask-position:center;-webkit-mask-repeat:no-repeat;-webkit-mask-size:contain}
.needle{position:absolute;inset:0}
</style>
<h1>Needle &amp; Dial</h1><p>Radio from the Internet Archive</p>
<svg class="ticks" width="1200" height="32">${Array.from({ length: 61 }, (_, i) => `<path d="M${i * 20} 32V${i % 5 ? 16 : 0}" stroke="${KEY}" stroke-width="${i % 5 ? 2 : 4.5}"/>`).join('')}</svg>
<div class="row">${FIVE.map((S) => `<div style="background:url(${data('image/png', SHEETS, S.key + '-240.png')})"><b style="${call(S)}"></b></div>`).join('')}</div>
${needle(720, 262, 25, 11)}`;

// An .ico holding one PNG (the format every browser since 2007 reads): its directory, then the image.
function ico(png, px) {
  const head = Buffer.alloc(22);
  head.writeUInt16LE(0, 0); head.writeUInt16LE(1, 2); head.writeUInt16LE(1, 4); // reserved, an icon, one image
  head.writeUInt8(px, 6); head.writeUInt8(px, 7); head.writeUInt8(0, 8); head.writeUInt8(0, 9);
  head.writeUInt16LE(1, 10); head.writeUInt16LE(32, 12); head.writeUInt32LE(png.length, 14); head.writeUInt32LE(22, 18);
  return Buffer.concat([head, png]);
}

(async () => {
  const python = (...a) => execFileSync(process.env.PYTHON || 'python3', a, { stdio: 'inherit' });
  python(path.join(__dirname, 'posters.py'), '--sheets', SHEETS);
  const browser = await pw.chromium.launch({ executablePath: process.env.CHROME_PATH || '/usr/bin/google-chrome' });
  const page = await browser.newPage({ deviceScaleFactor: 1 });
  async function shot(html, w, h, transparent, jpeg) {
    await page.setViewportSize({ width: w, height: h });
    await page.setContent(html, { waitUntil: 'load' });
    await page.evaluate(() => document.fonts.ready);
    return page.screenshot(jpeg ? { type: 'jpeg', quality: 90 } : { type: 'png', omitBackground: !!transparent });
  }
  const svg = fs.readFileSync(path.join(OUT, 'icon.svg'), 'utf8');
  const icon = (s, px) => `<!doctype html><style>html,body{margin:0;background:transparent}svg{display:block;width:${px}px;height:${px}px}</style>${s}`;
  fs.writeFileSync(path.join(OUT, 'favicon.ico'), ico(await shot(icon(svg, 32), 32, 32, true), 32));
  const square = svg.replace('<rect width="64" height="64" rx="14"', '<rect width="64" height="64" rx="0"');
  if (square === svg) throw new Error("icon.svg's background isn't the rect this expects");
  fs.writeFileSync(path.join(OUT, 'apple-touch-icon.png'), await shot(icon(square, 180), 180, 180));
  for (const px of [192, 512]) fs.writeFileSync(path.join(OUT, `app-${px}.png`), await shot(icon(svg, px), px, px, true));
  // Whatever shape a phone cuts keeps the middle circle of 80% across: the needle's ring goes inside it, and the ground,
  // the strip and its marks go on to the edges.
  let wide = svg;
  for (const [was, is] of [['viewBox="0 0 64 64"', 'viewBox="-6 -6 76 76"'], ['<rect width="64" height="64" rx="14"', '<rect x="-6" y="-6" width="76" height="76"'],
    ['M0 33h64v18H0z', 'M-6 33h76v18H-6z'], ['M7 33v9', 'M-3 33v6M7 33v9'], ['M57 33v6', 'M57 33v6M67 33v9'], ['M37 26v38', 'M37 26v44']]) {
    if (wide.split(was).length !== 2) throw new Error(`icon.svg doesn't hold ${was} once, as this expects`);
    wide = wide.replace(was, is);
  }
  fs.writeFileSync(path.join(OUT, 'app-mask.png'), await shot(icon(wide, 512), 512, 512));
  const og = path.join(OUT, 'og.png');
  fs.writeFileSync(og, await shot(card(), 1200, 630));
  // in 128 colours, all its few inks need: a quarter the weight, and some apps show no picture over 300 KB
  python('-c', "import sys; from PIL import Image; im = Image.open(sys.argv[1]).convert('RGB').quantize(128, dither=Image.Dither.NONE); im.save(sys.argv[1], optimize=True)", og);
  fs.mkdirSync(path.join(OUT, 'stations'), { recursive: true });
  for (const S of STATIONS) {
    const jpg = await shot(stationCard(S), 512, 512, false, true);
    // the name has two lines beside the picture: a longer one than The Taper's Section would run into it
    const over = await page.evaluate(() => { const r = document.querySelector('.name').getBoundingClientRect(); return r.width > 182 || r.height > 64; });
    if (over) throw new Error(`${S.key}: its name is too long for the card`);
    fs.writeFileSync(path.join(OUT, 'stations', S.key + '.jpg'), jpg);
  }
  await browser.close();
  fs.rmSync(SHEETS, { recursive: true });
  for (const f of ['favicon.ico', 'apple-touch-icon.png', 'app-192.png', 'app-512.png', 'app-mask.png', 'og.png', ...STATIONS.map((S) => `stations/${S.key}.jpg`)]) console.log(`icons/${f}: ${fs.statSync(path.join(OUT, f)).size} bytes`);
})().catch((e) => { console.error(e); process.exit(1); });
