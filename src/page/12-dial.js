// src/page/12-dial.js, part of the page's own script (audit M9): the dial: the rule it's read from, the pointer and what it is on.
// SPDX-License-Identifier: MPL-2.0
/* ---------- Dial ---------- */
// The rule runs the page's whole width. Its scales keep to the page's column (1240 px), past the bands' names at the
// left; on a narrow page they run nearly edge to edge.
const narrowDial = (W) => W < 700, edgeOf = (W) => Math.max(14, W * .024, (W - 1240) / 2), padOf = (W) => (narrowDial(W) ? [42, 16] : [edgeOf(W) + 58, edgeOf(W) + 12]); // a band's name starts on the column's edge (--gut)
const fx = (band, f, W) => { const [l, r] = padOf(W); return l + (f - RANGE[band][0]) / (RANGE[band][1] - RANGE[band][0]) * (W - l - r); };
const xf = (band, x, W) => { const [l, r] = padOf(W); return RANGE[band][0] + (x - l) / (W - l - r) * (RANGE[band][1] - RANGE[band][0]); };
const clampF = (band, f) => Math.min(RANGE[band][1], Math.max(RANGE[band][0], f));
// One pointer for the three scales, as on a set with a single tuning capacitor (the owner's idea; roadmap, Phase 2): the
// band switch leaves the pointer where it stands and reads the other scale there, so AM 640 is FM 89.4 and SW 6.195.
const posOf = (band, f) => (f - RANGE[band][0]) / (RANGE[band][1] - RANGE[band][0]);
const fAt = (band, x) => RANGE[band][0] + x * (RANGE[band][1] - RANGE[band][0]);
// What the dial and the tuning knob say they're on: the frequency in words, and the station there, if any.
const dialText = (b, f) => { const at = stationAt(b, f); return (b === 'AM' ? Math.round(f) + ' kilohertz AM' : b === 'SW' ? (f / 1000).toFixed(3) + ' megahertz shortwave' : f.toFixed(1) + ' megahertz FM') + (at ? ', ' + at.call + (at.name === at.call ? '' : ' ' + at.name) : ''); };
// Each scale's ticks, and the figures on it: on a wide page, and on a narrow one.
const SCALE = {
  AM: { tick: 10, wide: [600, 700, 800, 900, 1000, 1100, 1200, 1300, 1400, 1500, 1600, 1700], narrow: [600, 800, 1000, 1200, 1400, 1600], say: String },
  SW: { tick: 100, wide: [6000, 6500, 7000, 7500, 8000, 8500, 9000, 9500, 10000], narrow: [6000, 7000, 8000, 9000, 10000], say: (f) => String(f / 1000) },
  FM: { tick: .5, wide: [88, 90, 92, 94, 96, 98, 100, 102, 104, 106, 108], narrow: [88, 92, 96, 100, 104, 108], say: String },
};
// Labels in a row kept at least gap apart, in their order, each as near its own place as that allows.
function spread(xs, gap) {
  const g = xs.map((x) => ({ x, n: 1 }));
  for (let i = 1; i < g.length; i++) {
    const a = g[i - 1], b = g[i];
    if (b.x - a.x < (a.n + b.n) * gap / 2) { a.x = (a.x * a.n + b.x * b.n) / (a.n + b.n); a.n += b.n; g.splice(i, 1); i = Math.max(0, i - 2); }
  }
  return g.flatMap((c) => Array.from({ length: c.n }, (_, k) => c.x + (k - (c.n - 1) / 2) * gap));
}
// AM at the top, then shortwave, then FM, a little lower where a thin one comes first, to clear the strip's edge. The band that's on is drawn whole, its figures over its ticks and its
// stations' call letters under them, each on a patch of clear paper that the needle goes behind; the other two are a line each with a dot a station, there to compare and to switch to.
// WRITTEN is where the words are, to press: a station's call letters, and a band's name.
let WRITTEN = [];
function drawDial() {
  const svg = $('#dialSvg'), W = svg.clientWidth, H = svg.clientHeight; if (!W) return;
  const small = narrowDial(W), thin = small ? 13 : 14, top = R.band === 'AM' ? 0 : small ? 2 : 4, whole = H - 2 * thin - top, left = padOf(W)[0], out = [], px = (x) => x.toFixed(1); let y = top; WRITTEN = [];
  for (const band of ['AM', 'SW', 'FM']) {
    const act = R.band === band, [a, b] = RANGE[band], clear = (x, top, w) => `<rect x="${px(x - w / 2)}" y="${px(top)}" width="${px(w)}" height="14"/>`, line = y + (act ? (small ? whole - 11 : whole / 2 + 1) : thin / 2), across = `d="M${px(fx(band, a, W))} ${line}H${px(fx(band, b, W))}"`, g = [];
    const at = bandStations(band).map((S) => ({ S, x: fx(band, S.f, W) })).sort((p, q) => p.x - q.x).filter((o, i, all) => !i || o.x !== all[i - 1].x); // two stations on one frequency (840's) are one dot
    if (act) {
      const { tick, wide, narrow, say } = SCALE[band], figures = small ? narrow : wide;
      for (let f = Math.ceil(a / tick) * tick; f <= b + 1e-9; f += tick) g.push(`<path class="tick" d="M${px(fx(band, f, W))} ${line}v${figures.some((n) => Math.abs(n - f) < tick / 2) ? -11 : -6}"/>`);
      for (const n of figures) g.push(`${clear(fx(band, n, W), line - 25, say(n).length * 6)}<text class="n" x="${px(fx(band, n, W))}" y="${line - 14}">${say(n)}</text>`);
      if (!small) spread(at.map((o) => o.x), 46).forEach((lx, i) => g.push(`<path class="lead" d="M${px(at[i].x)} ${line + 6}L${px(lx)} ${line + 10}"/>${clear(lx, line + 10, 46)}<text class="c" x="${px(lx)}" y="${line + 21}">${at[i].S.call}</text>`) && WRITTEN.push({ S: at[i].S, box: [lx - 23, line + 7, lx + 23, line + 27] })); // call letters close together (KAPO and WHAH, 40 kHz apart) move apart, each still tied to its dot
      g.push(`<path class="base" ${across}/>`);
    } else g.push(`<path class="lane" ${across}/>`);
    for (const { x } of at) g.push(`<circle class="${act ? 'stn' : 'dot'}" cx="${px(x)}" cy="${line}" r="${act ? (small ? 4 : 4.6) : 2.4}"/>`);
    out.push(`<g${act ? ' class="act"' : ''}><text class="bn" x="${left - (small ? 10 : 14)}" y="${line + (act ? 5 : 4)}">${band}</text>${g.join('')}</g>`); WRITTEN.push({ band, box: [left - (small ? 42 : 58), y, left - 6, y + (act ? whole : thin)] }); y += act ? whole : thin;
  }
  svg.classList.toggle('small', small); svg.innerHTML = out.join('');
  drawNeedle();
}
// What's written on the dial under a press at (x, y) on it: { S }, a station, or { band }.
const writtenAt = (x, y) => WRITTEN.find(({ box: [l, t, r, b] }) => x >= l && x <= r && y - 2 >= t && y - 2 < b) || null; // the drawing starts 2 px down
function drawNeedle() {
  const W = $('#dialSvg').clientWidth, b = R.band, f = R.f[b]; $('#needle').style.left = fx(b, f, W) + 'px';
  // The dial and the tuning knob are one control in two places: both give the frequency and the station there.
  const vt = dialText(b, f);
  for (const el of [$('#tuneDial'), $('#tuneKnob')]) { el.setAttribute('aria-valuemin', RANGE[b][0]); el.setAttribute('aria-valuemax', RANGE[b][1]); el.setAttribute('aria-valuenow', f.toFixed(b === 'FM' ? 1 : 0)); if (el.getAttribute('aria-valuetext') !== vt) el.setAttribute('aria-valuetext', vt); }
  $('#tuneKnob .star').style.transform = `rotate(${posOf(b, f) * 1080}deg)`;
  const S = stationAt(b, f), say = `<b>${fqOf(b, f)}</b> ${b === 'SW' ? 'MHz' : b}${S ? ` <i>${esc(nameOf(S))}</i>` : ''}`; if (drawNeedle.said !== say) $('#num').innerHTML = drawNeedle.said = say; // on the poster, under its call letters
  pressGo();
}
// The tuning eye, in the middle of the knob, is a printer's register mark: three of them, one in each ink, that come
// together on a station.
function drawEye(s) {
  const o = R.on ? (1 - s) * 13 : 0, mark = (c, x, y) => `<g class="${c}" transform="translate(${x.toFixed(1)} ${y.toFixed(1)})"><circle cx="50" cy="50" r="24"/><path d="M50 8v84M8 50h84"/></g>`;
  $('#eye').innerHTML = mark('b', o, -o * .5) + mark('a', -o, o * .4) + mark('k', 0, 0);
}
