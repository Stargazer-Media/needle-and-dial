// looks/a/dial.js: look A's dial, in place of src/page/12-dial.js: the scales printed on the lit glass, the pointer, the eye.
// SPDX-License-Identifier: MPL-2.0
const TALL = matchMedia('(max-width:899px)');
const padOf = (W) => W * (TALL.matches ? 0.095 : 0.066);
const fx = (band, f, W) => padOf(W) + (f - RANGE[band][0]) / (RANGE[band][1] - RANGE[band][0]) * (W - 1.7 * padOf(W));
const xf = (band, x, W) => RANGE[band][0] + (x - padOf(W)) / (W - 1.7 * padOf(W)) * (RANGE[band][1] - RANGE[band][0]);
const clampF = (band, f) => Math.min(RANGE[band][1], Math.max(RANGE[band][0], f));
const posOf = (band, f) => (f - RANGE[band][0]) / (RANGE[band][1] - RANGE[band][0]);
const fAt = (band, x) => RANGE[band][0] + x * (RANGE[band][1] - RANGE[band][0]);
const dialText = (b, f) => { const at = stationAt(b, f); return (b === 'AM' ? Math.round(f) + ' kilohertz AM' : b === 'SW' ? (f / 1000).toFixed(3) + ' megahertz shortwave' : f.toFixed(1) + ' megahertz FM') + (at ? ', ' + at.call + (at.name === at.call ? '' : ' ' + at.name) : ''); };
// Labels in a row kept at least gap apart, in their order, each as near its own place as that allows.
function spread(xs, gap) {
  const g = xs.map((x) => ({ x, n: 1, lx: x }));
  for (let i = 1; i < g.length; i++) { // clusters of labels that would touch, each centred on its stations
    if (g[i].x - g[i].n * gap / 2 + gap / 2 - (g[i - 1].x + g[i - 1].n * gap / 2 - gap / 2) < gap) {
      const a = g[i - 1], b = g[i]; a.x = (a.x * a.n + b.x * b.n) / (a.n + b.n); a.n += b.n; g.splice(i, 1); i = Math.max(0, i - 2);
    }
  }
  return g.flatMap((c) => Array.from({ length: c.n }, (_, k) => c.x + (k - (c.n - 1) / 2) * gap));
}
function drawDial() {
  const svg = $('#dialSvg'); if (!svg.clientWidth) return;
  const tall = TALL.matches, W = tall ? 302 : 626, H = tall ? 96 : 150, rowH = tall ? 31 : 48, y0 = tall ? 3 : 5, out = [];
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
  BANDS.slice().sort((a, b) => 'AM SW FM'.indexOf(a) - 'AM SW FM'.indexOf(b)).forEach((band, k) => {
    const act = R.band === band, top = y0 + k * rowH, line = top + (tall ? 15.5 : 20), [a, b] = RANGE[band];
    const minor = band === 'AM' ? 10 : band === 'SW' ? 100 : 0.5;
    const labels = band === 'AM' ? (tall ? [600, 800, 1000, 1200, 1400, 1600] : [550, 600, 700, 800, 900, 1000, 1100, 1200, 1300, 1400, 1500, 1600, 1700])
      : band === 'SW' ? (tall ? [6000, 7000, 8000, 9000, 10000] : [6000, 6500, 7000, 7500, 8000, 8500, 9000, 9500, 10000]) : (tall ? [88, 92, 96, 100, 104, 108] : [88, 90, 92, 94, 96, 98, 100, 102, 104, 106, 108]);
    const g = [];
    if (act) g.push(`<rect class="on" x="${tall ? 2 : 4}" y="${top - (tall ? .5 : 1)}" width="${W - (tall ? 4 : 8)}" height="${rowH - 1}" rx="${tall ? 6 : 8}"/>`);
    g.push(`<text class="bn" x="${tall ? 7 : 12}" y="${line + (tall ? 3.5 : 5)}">${band}</text>`, `<path d="M${fx(band, a, W)} ${line}H${fx(band, b, W)}" stroke-width="1"/>`);
    for (let f = Math.ceil(a / minor) * minor; f <= b + 1e-9; f += minor) { const x = fx(band, f, W).toFixed(1), major = labels.some((L) => Math.abs(L - f) < minor / 2); g.push(`<path d="M${x} ${line}v${major ? (tall ? 7 : 9) : (tall ? 3.5 : 5)}" stroke-width="${major ? 1.5 : .8}"/>`); }
    labels.forEach((L) => g.push(`<text class="n" x="${fx(band, L, W)}" y="${line - (tall ? 4 : 5)}">${band === 'AM' ? L / 10 : band === 'SW' ? L / 1000 : L}</text>`));
    const st = bandStations(band).map((S) => ({ S, x: fx(band, S.f, W) })).sort((p, q) => p.x - q.x).filter((o, i, l) => !i || o.x !== l[i - 1].x), lx = spread(st.map((o) => o.x), 43);
    st.forEach(({ S, x }, i) => { g.push(`<circle class="s" cx="${x.toFixed(1)}" cy="${line}" r="${act ? (tall ? 2.6 : 3.2) : 2.4}"/>`); if (act && !tall) g.push(`<path class="s" d="M${x.toFixed(1)} ${line + 9.5}L${lx[i].toFixed(1)} ${line + 13.5}" stroke-width=".9"/><text class="c" x="${lx[i].toFixed(1)}" y="${line + 23.5}">${S.call}</text>`); });
    out.push(`<g class="b${act ? ' act' : ''}">${g.join('')}</g>`);
  });
  svg.innerHTML = out.join('');
  drawNeedle();
}
function drawFlag() {
  const fl = $('#flag'), W = $('#dialSvg').clientWidth, { S } = strongest(), show = R.on && W > 0 && TALL.matches && !!TUNED && S === TUNED;
  if (show) { const x = fx(R.band, R.f[R.band], W); if (fl.textContent !== S.call) fl.textContent = S.call; fl.style.left = x + 'px'; fl.classList.toggle('left', x > W * .8); }
  fl.classList.toggle('show', show);
}
function drawNeedle() {
  const svg = $('#dialSvg'), W = svg.clientWidth, b = R.band, f = R.f[b]; $('#needle').style.left = fx(b, f, W) + 'px'; drawFlag();
  const vt = dialText(b, f);
  for (const el of [$('#dial'), $('#tuneKnob')]) { el.setAttribute('aria-valuemin', RANGE[b][0]); el.setAttribute('aria-valuemax', RANGE[b][1]); el.setAttribute('aria-valuenow', f.toFixed(b === 'FM' ? 1 : 0)); if (el.getAttribute('aria-valuetext') !== vt) el.setAttribute('aria-valuetext', vt); }
  turnKnob($('#tuneKnob'), posOf(b, f) * 1080);
}
// A knob turned to an angle: the pictures of it show one flute's worth of turn (15 degrees in six steps, its 24 flutes
// being alike), lit from the same side whichever way it points, and the painted dot goes the whole way round.
function turnKnob(el, deg) { el.querySelector('.ind').style.transform = `rotate(${deg}deg)`; el.style.setProperty('--f', Math.floor((((deg % 15) + 15) % 15) / 2.5)); }
function drawEye(s) {
  const h = (1 - s) * 72 + 7, r = 33, p = (d) => `${(50 + r * Math.cos(d * Math.PI / 180)).toFixed(2)} ${(50 + r * Math.sin(d * Math.PI / 180)).toFixed(2)}`, wedge = (at) => `<path d="M50 50L${p(at - h / 2)}A${r} ${r} 0 0 1 ${p(at + h / 2)}Z" class="gap"/>`;
  $('#eye').innerHTML = `<defs><radialGradient id="eg"><stop offset=".25" stop-color="#d6ffe0"/><stop offset=".7" stop-color="#53e08d"/><stop offset="1" stop-color="#1c9a5b"/></radialGradient><linearGradient id="er" x1="0" y1="0" x2=".5" y2="1"><stop offset="0" stop-color="#fff"/><stop offset=".45" stop-color="#aab2b0"/><stop offset=".55" stop-color="#69736f"/><stop offset="1" stop-color="#e6ebe8"/></linearGradient></defs><circle cx="50" cy="50" r="46" fill="url(#er)"/><circle cx="50" cy="50" r="39" fill="#07130e"/><circle cx="50" cy="50" r="${r}" fill="url(#eg)" opacity="${R.on ? 1 : .12}"/>${wedge(90)}${wedge(270)}<circle cx="50" cy="50" r="11" fill="#07130e"/>`;
}
