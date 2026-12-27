// looks/c/dial.js: look C's dial, in place of src/page/12-dial.js: a printer's rule across the sheet, and the register mark.
// SPDX-License-Identifier: MPL-2.0
const NARROW = matchMedia('(max-width:1079px)');
let PRESS_UP = false; // the press (extra.js) is set up once the rest of the page's script has run
const padOf = (W) => (W < 700 ? [42, 16] : [Math.max(64, (W - 1240) / 2 + 58), Math.max(26, (W - 1240) / 2 + 12)]);
const fx = (band, f, W) => { const [a, b] = padOf(W); return a + (f - RANGE[band][0]) / (RANGE[band][1] - RANGE[band][0]) * (W - a - b); };
const xf = (band, x, W) => { const [a, b] = padOf(W); return RANGE[band][0] + (x - a) / (W - a - b) * (RANGE[band][1] - RANGE[band][0]); };
const clampF = (band, f) => Math.min(RANGE[band][1], Math.max(RANGE[band][0], f));
const posOf = (band, f) => (f - RANGE[band][0]) / (RANGE[band][1] - RANGE[band][0]);
const fAt = (band, x) => RANGE[band][0] + x * (RANGE[band][1] - RANGE[band][0]);
const dialText = (b, f) => { const at = stationAt(b, f); return (b === 'AM' ? Math.round(f) + ' kilohertz AM' : b === 'SW' ? (f / 1000).toFixed(3) + ' megahertz shortwave' : f.toFixed(1) + ' megahertz FM') + (at ? ', ' + at.call + (at.name === at.call ? '' : ' ' + at.name) : ''); };
// Labels in a row kept at least gap apart, in their order, each as near its own place as that allows.
function spread(xs, gap) {
  const g = xs.map((x) => ({ x, n: 1 }));
  for (let i = 1; i < g.length; i++) {
    const a = g[i - 1], b = g[i];
    if (b.x - a.x < (a.n + b.n) * gap / 2) { a.x = (a.x * a.n + b.x * b.n) / (a.n + b.n); a.n += b.n; g.splice(i, 1); i = Math.max(0, i - 2); }
  }
  return g.flatMap((c) => Array.from({ length: c.n }, (_, k) => c.x + (k - (c.n - 1) / 2) * gap));
}
function drawDial() {
  const svg = $('#dialSvg'), W = svg.clientWidth, H = svg.clientHeight; if (!W) return;
  const small = W < 700, thin = small ? 13 : 14, wide = H - 2 * thin, out = [], left = padOf(W)[0]; let y = 0;
  for (const band of ['AM', 'SW', 'FM']) {
    const act = R.band === band, [a, b] = RANGE[band], x0 = fx(band, a, W), x1 = fx(band, b, W), h = act ? wide : thin, line = y + (act ? (small ? wide - 11 : wide / 2 + 1) : thin / 2), g = [];
    const st = bandStations(band).map((S) => ({ S, x: fx(band, S.f, W) })).sort((p, q) => p.x - q.x).filter((o, i, l) => !i || o.x !== l[i - 1].x);
    if (act) {
      const minor = band === 'AM' ? 10 : band === 'SW' ? 100 : 0.5, labels = band === 'AM' ? (small ? [600, 800, 1000, 1200, 1400, 1600] : [600, 700, 800, 900, 1000, 1100, 1200, 1300, 1400, 1500, 1600, 1700])
        : band === 'SW' ? (small ? [6000, 7000, 8000, 9000, 10000] : [6000, 6500, 7000, 7500, 8000, 8500, 9000, 9500, 10000]) : (small ? [88, 92, 96, 100, 104, 108] : [88, 90, 92, 94, 96, 98, 100, 102, 104, 106, 108]);
      for (let f = Math.ceil(a / minor) * minor; f <= b + 1e-9; f += minor) { const x = fx(band, f, W).toFixed(1), major = labels.some((L) => Math.abs(L - f) < minor / 2); g.push(`<path class="tick" d="M${x} ${line}v${major ? -11 : -6}"/>`); }
      labels.forEach((L) => g.push(`<text class="n" x="${fx(band, L, W).toFixed(1)}" y="${line - 14}">${band === 'AM' ? L : band === 'SW' ? L / 1000 : L}</text>`));
      if (!small) { const lx = spread(st.map((o) => o.x), 46); st.forEach(({ S, x }, i) => g.push(`<path class="lead" d="M${x.toFixed(1)} ${line + 6}L${lx[i].toFixed(1)} ${line + 10}"/><text class="c" x="${lx[i].toFixed(1)}" y="${line + 21}">${S.call}</text>`)); }
      g.push(`<path class="base" d="M${x0} ${line}H${x1}"/>`); st.forEach(({ x }) => g.push(`<circle class="town" cx="${x.toFixed(1)}" cy="${line}" r="${small ? 4 : 4.6}"/>`));
    } else {
      g.push(`<path class="lane" d="M${x0} ${line}H${x1}"/>`); st.forEach(({ x }) => g.push(`<circle class="dot" cx="${x.toFixed(1)}" cy="${line}" r="2.4"/>`));
    }
    out.push(`<g class="${act ? 'act' : ''}"><text class="bn" x="${left - (small ? 10 : 14)}" y="${line + (act ? 5 : 4)}">${band}</text>${g.join('')}</g>`); y += h;
  }
  svg.innerHTML = out.join('');
  drawNeedle();
}
function drawFlag() {
  const fl = $('#flag'), W = $('#dialSvg').clientWidth, { S } = strongest(), show = R.on && W > 0 && W < 700 && !!TUNED && S === TUNED;
  if (show) { const x = fx(R.band, R.f[R.band], W); if (fl.textContent !== S.call) fl.textContent = S.call; fl.style.left = x + 'px'; fl.classList.toggle('left', x > W * .8); }
  fl.classList.toggle('show', show);
}
function drawNeedle() {
  const svg = $('#dialSvg'), W = svg.clientWidth, b = R.band, f = R.f[b]; $('#needle').style.left = fx(b, f, W) + 'px'; drawFlag();
  const vt = dialText(b, f);
  for (const el of [$('#dial'), $('#tuneKnob')]) { el.setAttribute('aria-valuemin', RANGE[b][0]); el.setAttribute('aria-valuemax', RANGE[b][1]); el.setAttribute('aria-valuenow', f.toFixed(b === 'FM' ? 1 : 0)); if (el.getAttribute('aria-valuetext') !== vt) el.setAttribute('aria-valuetext', vt); }
  $('#tuneKnob .ind').style.transform = `rotate(${posOf(b, f) * 1080}deg)`; $('#tuneKnob .ln').style.transform = `rotate(${posOf(b, f) * 1080}deg)`;
  const at = strongest(), S = at.s > .9 ? at.S : null, n = b === 'AM' ? Math.round(f) : b === 'SW' ? (f / 1000).toFixed(3) : f.toFixed(1), say = `<b>${n}</b> ${b === 'SW' ? 'MHz' : b}` + (S && S.name !== S.call ? ` <i>${S.name}</i>` : ''); if ($('#num').innerHTML !== say) $('#num').innerHTML = say;
  if (PRESS_UP) pressGo();
}
// The tuning eye is the printer's register mark: three of them, one in each ink, that come together on a station.
function drawEye(s) {
  const o = R.on ? (1 - s) * 13 : 0, m = (c, x, y) => `<g class="${c}" transform="translate(${x.toFixed(1)} ${y.toFixed(1)})"><circle cx="50" cy="50" r="24"/><path d="M50 8v84M8 50h84"/></g>`;
  $('#eye').innerHTML = m('b', o, -o * .5) + m('a', -o, o * .4) + m('k', 0, 0);
}

