// looks/b/extra.js: look B's road. Every station stands on it, in the order of its frequency, and tuning drives there.
// SPDX-License-Identifier: MPL-2.0
/* ---------- The road ---------- */
// Where things are, in the drawing's own units (a car is about two and a half): the pictures of the road start at x0, each tw wide,
// and stand h tall, the road's own foot at their lower edge; each station's building at its x; each band from one x to another.
const ROAD = { x0: -15, tw: 13.5, n: 9, h: 6.6, litW: 9, lane: .415, sky: 3.19,
  at: { numbers: 4.3, whodunit: 11.95, midnight: 17.5, wemp: 23.15, kotw: 26.5, rocket: 31.35, saddle: 37.5, jukebox: 42.6, mission: 48.15, laugh: 54.05, gramophone: 60.05, storytime: 65.75, nocturne: 71.75, freeform: 78.35, tapers: 84.8 },
  lit: { numbers: 0.2, whodunit: 7.8, midnight: 13.4, wemp: 19.1, kotw: 22.4, rocket: 27.2, saddle: 33.4, jukebox: 38.5, mission: 44.0, laugh: 50.0, gramophone: 56.0, storytime: 61.7, nocturne: 67.7, freeform: 74.3, tapers: 80.7 }, // where each one's picture of its lights begins
  ends: { SW: [.8, 8.4], AM: [9.6, 68.6], FM: [69.2, 88.8] } };
const DRIVE = { x: null, to: 0, v: 0, u: 60, ax: 0, w: 0, t: 0, raf: 0, dir: 1, roll: 0, sw: 0, swv: 0, cut: 0, shown: new Map(), tiles: [] };
const roadStops = (b) => [[RANGE[b][0], ROAD.ends[b][0]], ...bandStations(b).filter((S) => ROAD.at[S.key] != null).sort((p, q) => p.f - q.f).map((S) => [S.f, ROAD.at[S.key]]), [RANGE[b][1], ROAD.ends[b][1]]];
function roadX(b, f) { const P = roadStops(b); for (let i = 1; i < P.length; i++) if (f <= P[i][0]) { const [a, x] = P[i - 1], [c, y] = P[i]; return c > a ? x + (y - x) * (f - a) / (c - a) : y; } return ROAD.ends[b][1]; }
function roadF(b, x) { const P = roadStops(b); for (let i = 1; i < P.length; i++) if (x <= P[i][1]) { const [a, p] = P[i - 1], [c, q] = P[i]; return q > p ? a + (c - a) * Math.max(0, x - p) / (q - p) : c; } return RANGE[b][1]; }
const roadImg = (src, x, w, into, cls) => { const i = new Image(); i.alt = ''; i.decoding = 'async'; i.className = cls; i.src = 'looks/b/' + src + '.webp'; i.style.left = `calc(${(x - ROAD.x0).toFixed(3)}*var(--u))`; i.style.width = `calc(${w}*var(--u))`; into.append(i); return i; };
// The pictures near the car, or near where it's going, are fetched as they come up; under them, a small one of the whole road.
function roadLoad(x) {
  const half = DRIVE.w / DRIVE.u, a = Math.max(0, Math.floor((x - half - ROAD.x0) / ROAD.tw)), b = Math.min(ROAD.n - 1, Math.floor((x + half - ROAD.x0) / ROAD.tw));
  for (let i = a; i <= b; i++) if (!DRIVE.tiles[i]) { DRIVE.tiles[i] = roadImg('road-' + i, ROAD.x0 + i * ROAD.tw, ROAD.tw + .02, $('#world'), 'tile'); roadImg('street-' + i, ROAD.x0 + i * ROAD.tw, ROAD.tw, $('#lights'), 'street'); }
  for (const k in ROAD.at) if (!DRIVE.shown.has(k) && Math.abs(ROAD.at[k] - x) < half + ROAD.litW / 2) DRIVE.shown.set(k, roadImg('lit-' + k, ROAD.lit[k], ROAD.litW, $('#lights'), 'lit'));
}
function roadPlace() {
  const { x, u, ax } = DRIVE, px = (el, v) => { el.style.transform = `translate3d(${v.toFixed(2)}px,0,0)`; }, W = $('#world'), base = ax - (x - ROAD.x0) * u;
  px(W, base); px($('#lights'), base); px($('#far'), -(x * .26 + 1) * u); px($('#clouds'), -(x * .07 * u)); px($('#fog'), -((x * u * 1.1) % 1200)); px($('#near'), -((x * 1.5 * u) % (17.33 * u)));
  const c = $('#car'); c.style.setProperty('--d', DRIVE.dir); c.style.setProperty('--r', Math.floor((DRIVE.roll * 57.3 % 36) / 3));
}
function sceneSize() {
  const s = $('#scene'), w = s.clientWidth, h = s.clientHeight; if (!w) return;
  const u = Math.max(26, Math.min(h / 7.35, w / 6.1)); DRIVE.u = Math.round(u * ROAD.tw) / ROAD.tw; DRIVE.w = w; DRIVE.ax = w / 2 - Math.min(.75, w / DRIVE.u * .06) * DRIVE.u; // the building and its sign, together, in the middle
  s.style.setProperty('--u', DRIVE.u + 'px'); s.style.setProperty('--ax', DRIVE.ax + 'px');
  if (DRIVE.x == null) DRIVE.x = DRIVE.to = roadX(R.band, R.f[R.band]);
  roadLoad(DRIVE.x); roadPlace(); sceneLight();
}
function sceneGo() {
  if (DRIVE.x == null) return;
  DRIVE.to = roadX(R.band, R.f[R.band]); sceneLight();
  if (CALM.matches) { DRIVE.x = DRIVE.to; DRIVE.v = 0; roadLoad(DRIVE.x); roadPlace(); return; } // asked for less motion: there at once
  if (!DRIVE.raf) { DRIVE.t = performance.now(); DRIVE.raf = requestAnimationFrame(driveStep); }
}
// The drive: a spring towards where the dial is. From one band's road to another's it's a long way: dust, and then nearly there.
function driveStep(t) {
  const D = DRIVE, dt = Math.min(.04, Math.max(.001, (t - D.t) / 1000)), was = D.v; D.t = t;
  if (Math.abs(D.to - D.x) > 24 && !D.cut) { D.cut = t; $('#scene').classList.add('dust'); roadLoad(D.to); }
  if (D.cut && t - D.cut > 190) { if (Math.abs(D.to - D.x) > 24) { const s = Math.sign(D.to - D.x); D.x = D.to - s * 6; D.v = s * 9; } D.cut = 0; $('#scene').classList.remove('dust'); }
  const k = 7.5; D.v += ((D.to - D.x) * k * k - 2 * k * D.v) * dt; D.v = Math.max(-60, Math.min(60, D.v)); const dx = D.v * dt; D.x += dx; D.roll += Math.abs(dx) / .225;
  if (Math.abs(D.v) > 1.2 && Math.sign(D.v) !== D.dir) D.dir = Math.sign(D.v);
  const acc = Math.max(-90, Math.min(90, (D.v - was) / dt)); D.swv += (-D.sw * 60 - D.swv * 3.2 - acc * .9) * dt; D.sw += D.swv * dt;
  $('#mark').style.transform = `rotate(${D.sw.toFixed(3)}deg)`; $('#car').style.setProperty('--p', (-acc * D.dir * .016).toFixed(2) + 'deg');
  if (Math.abs(D.v) > .4) roadLoad(D.x);
  const still = Math.abs(D.to - D.x) < .002 && Math.abs(D.v) < .01 && Math.abs(D.sw) < .02 && Math.abs(D.swv) < .05 && !D.cut;
  if (still) { D.x = D.to; D.v = 0; $('#mark').style.transform = ''; }
  roadPlace(); D.raf = still ? 0 : requestAnimationFrame(driveStep);
}
// Who's lit: every station on the air a little, all evening, and the one that's tuned as brightly as it comes in.
function sceneLight() {
  if (DRIVE.x == null) return;
  const f = R.f[R.band], { s } = strongest(), t = nowS(); $('#scene').style.setProperty('--static', R.on ? (1 - s).toFixed(3) : 0);
  for (const [k, el] of DRIVE.shown) { const S = STATIONS.find((x) => x.key === k), air = S && holds(S, t), v = air && R.on && S.band === R.band ? signalOf(S, f) : 0; el.style.opacity = air ? (R.on ? .3 : .42) + (R.on ? .7 : 0) * v : 0; el.classList.toggle('up', v > .9); }
}
// The road itself can be dragged along, and a tap on a station's building drives there and switches on, as its row in the list does.
(() => {
  const s = $('#scene'); let g = null;
  s.addEventListener('pointerdown', (e) => { if (e.button) return; g = { x: e.clientX, at: DRIVE.to, moved: false }; });
  s.addEventListener('pointermove', (e) => { if (!g) return; const dx = e.clientX - g.x; if (!g.moved && Math.abs(dx) < 7) return; if (!g.moved) { g.moved = true; try { s.setPointerCapture(e.pointerId); } catch (err) {} s.classList.add('pull'); } cancelAnimationFrame(SWEEP); R.f[R.band] = clampF(R.band, roadF(R.band, g.at - dx / DRIVE.u)); drawNeedle(); });
  const up = (e) => { if (!g) return; const { moved } = g; g = null; s.classList.remove('pull'); if (moved) { afc(); renderPresets(); return; } if (e.type !== 'pointerup') return;
    const x = DRIVE.x + (e.clientX - s.getBoundingClientRect().left - DRIVE.ax) / DRIVE.u, S = STATIONS.filter((q) => holds(q, nowS()) && ROAD.at[q.key] != null).map((q) => [q, Math.abs(ROAD.at[q.key] + .5 - x)]).sort((a, b) => a[1] - b[1])[0];
    if (S && S[1] < 3) { if (!R.on) power(true); sweepTo(S[0].band, S[0].f, S[0].band === R.band ? 700 : 1); } };
  s.addEventListener('pointerup', up); s.addEventListener('pointercancel', up);
})();
{ const w = roadImg('road', ROAD.x0, ROAD.tw * ROAD.n, $('#world'), 'tile'); w.style.filter = 'blur(1px)'; }
// The volume gauge's face: nought to ten, over three quarters of a turn.
$('#volFace').innerHTML = Array.from({ length: 21 }, (_, i) => { const a = (-135 + i * 13.5) * Math.PI / 180, p = (r) => `${(50 + r * Math.sin(a)).toFixed(2)} ${(50 - r * Math.cos(a)).toFixed(2)}`; return `<path d="M${p(36)}L${p(i % 2 ? 33.5 : 31)}" class="${i > 16 ? 'hi' : ''}"/>` + (i % 10 ? '' : `<text x="${(50 + 23 * Math.sin(a)).toFixed(1)}" y="${(50 - 23 * Math.cos(a) + 3.6).toFixed(1)}">${i / 2}</text>`); }).join('');
// The card keeps one height: where what's on next has no room left on it, its line goes.
new MutationObserver(() => { const l = $('#card .links'), n = $('#card .nextup'); if (n) n.style.visibility = l.scrollHeight > l.clientHeight + 3 ? 'hidden' : ''; }).observe($('#card'), { childList: true });
ROAD_UP = true; new ResizeObserver(sceneSize).observe($('#scene')); sceneSize(); NARROW.addEventListener('change', drawDial);
