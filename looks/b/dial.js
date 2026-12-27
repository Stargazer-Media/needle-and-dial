// looks/b/dial.js: look B's dial, in place of src/page/12-dial.js: the three bands as three roads on a map, the pin, the moon.
// SPDX-License-Identifier: MPL-2.0
const NARROW = matchMedia('(max-width:1079px)');
let ROAD_UP = false; // the road (extra.js) is laid once the rest of the page's script has run
const padL = (W) => (W < 560 ? 38 : 58), padR = (W) => (W < 560 ? 14 : 26);
const fx = (band, f, W) => padL(W) + (f - RANGE[band][0]) / (RANGE[band][1] - RANGE[band][0]) * (W - padL(W) - padR(W));
const xf = (band, x, W) => RANGE[band][0] + (x - padL(W)) / (W - padL(W) - padR(W)) * (RANGE[band][1] - RANGE[band][0]);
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
// The band that's tuned is the wide road, with its towns named; the other two are the thin ones beside it.
function drawDial() {
  const svg = $('#dialSvg'), W = svg.clientWidth, H = svg.clientHeight; if (!W) return;
  const small = W < 560, thin = small ? 14 : 16, wide = H - 2 * thin, out = []; let y = 0;
  for (const band of ['AM', 'SW', 'FM']) {
    const act = R.band === band, [a, b] = RANGE[band], x0 = fx(band, a, W), x1 = fx(band, b, W), h = act ? wide : thin, line = y + (act ? (small ? wide - 11 : wide / 2) : thin / 2 - .5), g = [];
    const st = bandStations(band).map((S) => ({ S, x: fx(band, S.f, W) })).sort((p, q) => p.x - q.x).filter((o, i, l) => !i || o.x !== l[i - 1].x);
    if (act) {
      const minor = band === 'AM' ? 10 : band === 'SW' ? 100 : 0.5, labels = band === 'AM' ? (small ? [600, 800, 1000, 1200, 1400, 1600] : [600, 700, 800, 900, 1000, 1100, 1200, 1300, 1400, 1500, 1600, 1700])
        : band === 'SW' ? (small ? [6000, 7000, 8000, 9000, 10000] : [6000, 6500, 7000, 7500, 8000, 8500, 9000, 9500, 10000]) : (small ? [88, 92, 96, 100, 104, 108] : [88, 90, 92, 94, 96, 98, 100, 102, 104, 106, 108]);
      g.push(`<path class="case" d="M${x0} ${line}H${x1}"/><path class="road" d="M${x0} ${line}H${x1}"/><path class="mid" d="M${x0} ${line}H${x1}"/>`);
      for (let f = Math.ceil(a / minor) * minor; f <= b + 1e-9; f += minor) { const x = fx(band, f, W).toFixed(1), major = labels.some((L) => Math.abs(L - f) < minor / 2); g.push(`<path class="tick" d="M${x} ${line - 7.5}v${major ? -5 : -2.5}"/>`); }
      labels.forEach((L) => g.push(`<text class="n" x="${fx(band, L, W).toFixed(1)}" y="${line - (small ? 14 : 14.5)}">${band === 'AM' ? L : band === 'SW' ? L / 1000 : L}</text>`));
      if (!small) { const lx = spread(st.map((o) => o.x), 47); st.forEach(({ S, x }, i) => g.push(`<path class="lead" d="M${x.toFixed(1)} ${line + 7}L${lx[i].toFixed(1)} ${line + 11}"/><text class="c" x="${lx[i].toFixed(1)}" y="${line + 21.5}">${S.call}</text>`)); }
      st.forEach(({ x }) => g.push(`<circle class="town" cx="${x.toFixed(1)}" cy="${line}" r="${small ? 4.5 : 5.5}"/>`));
    } else {
      g.push(`<path class="lane" d="M${x0} ${line}H${x1}"/>`); st.forEach(({ x }) => g.push(`<circle class="dot" cx="${x.toFixed(1)}" cy="${line}" r="2.6"/>`));
    }
    const w = small ? 26 : 34, t = act ? 16 : 12;
    out.push(`<g class="${act ? 'act' : ''}">${act ? `<rect class="tag" x="${small ? 2 : 8}" y="${line - t / 2 - 1}" width="${w}" height="${t + 2}" rx="4"/>` : ''}<text class="bn" x="${(small ? 2 : 8) + w / 2}" y="${line + 4.5}">${band}</text>${g.join('')}</g>`); y += h;
  }
  svg.innerHTML = out.join('');
  drawNeedle();
}
function drawFlag() {
  const fl = $('#flag'), W = $('#dialSvg').clientWidth, { S } = strongest(), show = R.on && W > 0 && W < 560 && !!TUNED && S === TUNED;
  if (show) { const x = fx(R.band, R.f[R.band], W); if (fl.textContent !== S.call) fl.textContent = S.call; fl.style.left = x + 'px'; fl.classList.toggle('left', x > W * .8); }
  fl.classList.toggle('show', show);
}
function drawNeedle() {
  const svg = $('#dialSvg'), W = svg.clientWidth, b = R.band, f = R.f[b]; $('#needle').style.left = fx(b, f, W) + 'px'; drawFlag();
  const vt = dialText(b, f);
  for (const el of [$('#dial'), $('#tuneKnob')]) { el.setAttribute('aria-valuemin', RANGE[b][0]); el.setAttribute('aria-valuemax', RANGE[b][1]); el.setAttribute('aria-valuenow', f.toFixed(b === 'FM' ? 1 : 0)); if (el.getAttribute('aria-valuetext') !== vt) el.setAttribute('aria-valuetext', vt); }
  turnWheel(posOf(b, f) * 1440);
  if (ROAD_UP) sceneGo();
}
// The tuning knob is a wheel off the car: twelve pictures of it take it through a tenth of a turn, its ten fins and ten
// bolts being alike, lit from the same side however far it's turned; the painted dot goes the whole way round.
function turnWheel(deg) { const k = $('#tuneKnob'); k.style.setProperty('--f', Math.floor((((deg % 36) + 36) % 36) / 3)); k.querySelector('.ind').style.transform = `rotate(${deg}deg)`; }
// The tuning eye is the moon: a thin crescent in the static, full on a station.
function drawEye(s) {
  const k = R.on ? .1 + .9 * s : .5, r = 34, rx = Math.abs(2 * k - 1) * r, far = k > .5 ? 1 : 0;
  $('#eye').innerHTML = `<defs><radialGradient id="mg" cx=".4" cy=".36" r=".75"><stop offset="0" stop-color="#fffaf0"/><stop offset=".7" stop-color="#ffe9cf"/><stop offset="1" stop-color="#f3c9ae"/></radialGradient><clipPath id="mc"><path d="M50 ${50 - r}A${r} ${r} 0 0 1 50 ${50 + r}A${rx.toFixed(2)} ${r} 0 0 ${far} 50 ${50 - r}Z"/></clipPath></defs><circle cx="50" cy="50" r="${r}" fill="#cfd8f0" opacity=".1"/><g clip-path="url(#mc)"><circle cx="50" cy="50" r="${r}" fill="url(#mg)"/><g fill="#d9b7a4" opacity=".55"><circle cx="62" cy="40" r="7"/><circle cx="55" cy="60" r="4.5"/><circle cx="70" cy="57" r="3.4"/><circle cx="44" cy="35" r="3.6"/><circle cx="38" cy="54" r="5.5"/><circle cx="58" cy="73" r="3"/></g></g>`;
  if (ROAD_UP) sceneLight();
}

