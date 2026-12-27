// looks/c/extra.js: look C's press. Each station is a poster in three inks; tuning slides its plates into register.
// SPDX-License-Identifier: MPL-2.0
/* ---------- The press ---------- */
// What each station is printed in: the poster's ground, its two colours, its key ink, and its call letters' width over their height.
const INKS = {
  whodunit: ['#7da394', '#a93424', '#4a5f63', '#2a191c', 4.484], midnight: ['#9a9f5f', '#5f3148', '#41573c', '#241627', 2.591], wemp: ['#9fb0ab', '#b23f2b', '#456372', '#152536', 2.793], kotw: ['#a9b078', '#a83b28', '#cf9630', '#1e2d1b', 5.376],
  rocket: ['#d07c50', '#8f2b24', '#3f6d74', '#1c1f3a', 4.975], saddle: ['#d9ad78', '#ab4b22', '#2f6e66', '#152e2e', 3.257], jukebox: ['#c98f7f', '#862a34', '#40705f', '#2c1520', 3.906], mission: ['#cbbb93', '#c04a27', '#55727c', '#17263a', 5.076],
  laugh: ['#d6a751', '#bd3a26', '#377670', '#3b1719', 6.289], gramophone: ['#a9b39a', '#9c4227', '#356a5e', '#331a1a', 4.219], storytime: ['#a3bfb3', '#ab3b29', '#33614a', '#172b33', 4.405], nocturne: ['#7a8fa0', '#ce744a', '#3d5874', '#161c33', 4.545],
  freeform: ['#d5853f', '#ad3a26', '#643e57', '#311526', 4.31], tapers: ['#a7ac93', '#a9462a', '#677f81', '#1f2a2c', 3.106], numbers: ['#6b9682', '#aa3425', '#648385', '#10232b', 3.509] };
const NIGHT = matchMedia('(prefers-color-scheme: dark)'); // a device in its dark setting gets the night print: the key ink as the ground, and the poster's ground as the lettering
const rgbOf = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255), blend = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t), hexOf = (c) => '#' + c.map((v) => Math.round(v * 255).toString(16).padStart(2, '0')).join('');
// The radio off is a first proof: the key plate alone, on a pale stock of the poster's colour (by night, a dark one).
const stockOf = ([F, , , K], dark) => (dark ? blend(rgbOf(K), rgbOf('#1e1a18'), .55) : blend(rgbOf(F), rgbOf('#f2e5ca'), .5)), proofInk = ([F, , , K], dark) => (dark ? blend(rgbOf(F), rgbOf('#d8cdb8'), .45) : rgbOf(K));
const PRESS = { gl: null, u: {}, key: '', q: 1, seen: null, ink: 0, t: 0, raf: 0, later: 0, tex: new Map(), let: {}, dirty: true, inView: true, seed: 0, d: 1 };
const PRESS_FS = `precision highp float;
uniform vec2 R,oA,oB,cen;uniform float D,cell,noise,seed,lam,fade,reach;uniform vec4 box,lb,q1,q2;uniform vec3 roll,P,F,G,Gp,A,B,K,Kg,L;uniform float night;uniform sampler2D obj,txt;
float hash(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
vec4 at(vec2 p){vec2 t=(p-box.xy)/box.z;if(t.x<0.||t.y<0.||t.x>1.||t.y>1.)return vec4(0.);vec4 c=texture2D(obj,t);return vec4(c.rgb*c.a,c.a);}
float call(vec2 p){vec2 t=(p-lb.xy)/lb.zw;if(t.x<0.||t.y<0.||t.x>1.||t.y>1.)return 0.;return texture2D(txt,t).a;}
float quiet=1.;
float dots(float cov,float ang,vec2 p,float c,float n,float s){float a=cos(ang),b=sin(ang);vec2 q=vec2(p.x*a+p.y*b,p.y*a-p.x*b)/c;cov=mix(cov,pow(hash(floor(q+.5)+s),2.2)*.8,n)*quiet;
 float th=.5-.25*(cos(q.x*6.28318)+cos(q.y*6.28318)),e=1.7/(c*D);return clamp((cov*1.06-.03-th)/e+.5,0.,1.)*step(.015,cov);}
float hush(vec2 p,vec4 q){vec2 d=max(max(q.xy-p,p-q.xy-q.zw),0.);return smoothstep(0.,34.,length(d));} // the static thins out round the words
vec3 ink(vec3 c,vec3 i,float d,float cut,vec3 off){vec3 m=c*(1.-d*(1.-i/P));return mix(m,mix(mix(c,off,d),m,cut),night);} // by day an ink darkens what it's laid on; by night, off the cut paper, it covers it
float laid(float w,vec2 p,float at){return clamp((w*1.5-p.x/R.x*D+at)/.32,0.,1.);}
void main(){
 vec2 p=vec2(gl_FragCoord.x,R.y-gl_FragCoord.y)/D,g=p-cen;vec4 o=at(p),a=at(p-oA),b=at(p-oB);float m=call(p),cut=max(o.a,m);
 float r=length(g),w=dots(laid(roll.x,p,-.1),.6,p,16.,0.,0.),wave=clamp((.5+.5*cos(r*6.28318/lam))*1.5-.62,0.,1.)*.55*clamp(1.25-r/reach,0.,1.)*mix(1.,.0,smoothstep(fade,fade+90.,p.y));
 float still=step(fade+60.,p.y),n=noise*(1.-still),calm=mix(1.,hush(p,q1)*hush(p,q2),min(1.,noise*1.5));
 vec3 c=mix(mix(G,F,w),mix(Gp,P,w),cut);
 float dr=dots(wave*w*(1.-cut),.38,g,cell*1.25,0.,0.);c*=1.-dr*(1.-(F*.82+A*.18)/max(F,vec3(.01)));
 float la=call(p-oA)*(1.-a.a),lb2=call(p-oB)*(1.-b.a),y=clamp((p.y-lb.y)/lb.w,0.,1.);
 quiet=calm;float dB=dots(max(b.g,lb2*smoothstep(.12,.92,y)*(1.-night))*laid(roll.y,p,-.1),1.309,g,cell,n,seed*3.)*step(p.y,fade+60.);
 float dA=dots(max(a.r,la*mix(1.,.3+.75*smoothstep(0.,.8,y),night))*laid(roll.z,p,-.1),.2618,g,cell,n,seed*7.)*step(p.y,fade+60.);
 float grey=o.b*.75+o.r*.5+o.g*.34+o.a*.045,dK=dots(max(mix(grey,o.b,roll.z),m*(1.-o.a)*(1.-night)*mix(.9,.2*smoothstep(.45,1.,y),roll.z)),.7854,g,cell*.86,n*.75,seed*11.)*step(p.y,fade+60.);
 c=ink(c,B,dB,cut,B);c=ink(c,A,dA,cut,A);c=ink(c,mix(Kg,K,w),dK,cut,mix(L,F,.25));
 c+=(hash(floor(gl_FragCoord.xy/max(1.,D))+.5)-.5)*.022;gl_FragColor=vec4(c,1.);}`;
// Which poster is on the press at the dial's frequency, and how near it is to register: 1 on the station, 0 half way to the next.
function proofAt(b, f) {
  const L = bandStations(b).filter((S) => INKS[S.key]).sort((p, q) => p.f - q.f); if (!L.length) return null;
  const S = L.reduce((x, y) => (Math.abs(y.f - f) < Math.abs(x.f - f) ? y : x)), i = L.indexOf(S), up = f > S.f, N = L[i + (up ? 1 : -1)], half = N ? Math.abs(N.f - S.f) / 2 : Math.max(1e-6, Math.abs(RANGE[b][up ? 1 : 0] - S.f));
  const w = b === 'AM' ? 14 : b === 'SW' ? 25 : .32, d = Math.max(0, Math.abs(f - S.f) - w * .3), lock = Math.max(half - w * .3, w * .5);
  return { S, N, q: 1 - Math.min(1, d / lock), t: N ? Math.min(.5, Math.abs(f - S.f) / half / 2) : 0 };
}
function pressTex(key) {
  const have = PRESS.tex.get(key); if (have) return have.ready ? have : null;
  const o = { ready: false, i: new Image(), l: new Image() }; PRESS.tex.set(key, o); o.i.decoding = o.l.decoding = 'async';
  const load = (im, src) => new Promise((ok, no) => { im.onload = ok; im.onerror = no; im.src = 'looks/c/' + src; });
  Promise.all([load(o.i, key + '.webp'), load(o.l, `call-${key}.svg`)]).then(() => { const { gl } = PRESS; o.t = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, o.t); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, o.i); texWay(gl); o.ready = true; pressGo(); }, () => {});
  return null;
}
const texWay = (gl) => { for (const [k, v] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, k, v); };
function pressStart() {
  const c = $('#sheet'), gl = c.getContext('webgl', { alpha: false, antialias: false, powerPreference: 'low-power' }); if (!gl) return false;
  const p = gl.createProgram(); for (const [t, s] of [[gl.VERTEX_SHADER, 'attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}'], [gl.FRAGMENT_SHADER, PRESS_FS]]) { const h = gl.createShader(t); gl.shaderSource(h, s); gl.compileShader(h); if (!gl.getShaderParameter(h, gl.COMPILE_STATUS)) { dlog('the press: ' + gl.getShaderInfoLog(h)); return false; } gl.attachShader(p, h); }
  gl.linkProgram(p); gl.useProgram(p); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.bindAttribLocation(p, 0, 'a'); gl.vertexAttribPointer(gl.getAttribLocation(p, 'a'), 2, gl.FLOAT, false, 0, 0);
  for (const n of 'R oA oB cen D cell noise seed lam fade reach box lb q1 q2 roll P F G Gp A B K Kg L night obj txt'.split(' ')) PRESS.u[n] = gl.getUniformLocation(p, n);
  gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE); gl.uniform1i(PRESS.u.obj, 0); gl.uniform1i(PRESS.u.txt, 1);
  PRESS.let = { t: gl.createTexture(), c: document.createElement('canvas'), key: '' }; PRESS.gl = gl; PRESS.tex.clear(); PRESS.dirty = true; return true;
}
// The page's own ink follows the poster's.
function pressInk(key) {
  if (!INKS[key]) return;
  const dark = NIGHT.matches, r = document.documentElement.style, [F, A, B, K] = INKS[key], id = [key, R.on, dark].join(' '), ground = R.on ? (dark ? K : F) : hexOf(stockOf(INKS[key], dark)), ink = R.on ? (dark ? hexOf(blend(rgbOf(F), rgbOf('#e8dabb'), .42)) : K) : hexOf(proofInk(INKS[key], dark));
  if (PRESS.said === id) return; PRESS.said = id;
  r.setProperty('--flood', ground); r.setProperty('--key', ink); r.setProperty('--ia', R.on ? A : ink); r.setProperty('--ib', R.on ? B : ink); document.querySelector('meta[name="theme-color"]').content = ground; // the browser's own bars, where they take a colour
}
function pressSize() {
  const s = $('#radio'), c = $('#sheet'), w = s.clientWidth, h = s.clientHeight; if (!w) return;
  const at = s.getBoundingClientRect(), of = (id) => { const r = $(id).getBoundingClientRect(); return [r.left - at.left, r.top - at.top, r.width, r.height]; };
  PRESS.d = Math.min(2, devicePixelRatio || 1); c.width = Math.round(w * PRESS.d); c.height = Math.round(h * PRESS.d);
  Object.assign(PRESS, { w, h, art: of('#art'), room: of('#room'), fade: of('#dial')[1] - 34, words: [$('header.top .sub').offsetHeight ? [...of('.mark').slice(0, 2), of('header.top .sub')[2], of('header.top')[1] + of('header.top')[3] - of('.mark')[1]] : of('.mark'), of('#num').map((v, i) => (i === 2 ? Math.min(v, w < 600 ? 128 : v) : v))], dirty: true }); pressGo();
}
// No WebGL here: a poster printed beforehand, and its call letters.
function pressFlat() { const p = proofAt(R.band, R.f[R.band]); if (!p) return; pressInk(p.S.key); $('#art').style.backgroundImage = `url(looks/c/p-${p.S.key}${NIGHT.matches ? '-night' : ''}.webp)`; $('#room').style.maskImage = $('#room').style.webkitMaskImage = `url(looks/c/call-${p.S.key}.svg)`; }
function pressGo() { if (!PRESS.gl) return pressFlat(); PRESS.dirty = true; if (!PRESS.raf && PRESS.inView) { PRESS.raf = requestAnimationFrame(pressStep); } }
function pressStep(t) {
  const X = PRESS, dt = Math.min(.05, Math.max(.001, (t - X.t) / 1000 || .016)); X.raf = 0; X.t = t; if (!X.w) return;
  const f = R.f[R.band], p = proofAt(R.band, f); if (!p) return;
  const k = p.S.key, calm = CALM.matches, ease = (s) => (calm ? 1 : 1 - Math.exp(-dt / s)), want = R.on ? p.q : 1;
  if (k !== X.key) { X.q = X.key && R.on ? Math.min(X.q, .1) : want; X.key = k; }
  pressInk(k);
  X.q = want < X.q ? want : X.q + (want - X.q) * ease(.1); if (want - X.q < .004) X.q = want;
  const next = p.N && INKS[p.N.key], g = NIGHT.matches ? 3 : 0, to = INKS[k].slice(0, 4).map((c, i) => (i !== g || !next ? rgbOf(c) : blend(rgbOf(c), rgbOf(next[g]), p.t * p.t * 4 * .5)));
  X.seen = X.seen && X.ink > 0 ? X.seen.map((c, i) => blend(c, to[i], ease(.13))) : to;
  const goal = R.on ? 1 : 0; X.ink = calm ? goal : goal ? Math.min(1, X.ink + dt / 1.5) : Math.max(0, X.ink - dt / .45);
  const moving = X.ink !== goal || X.q !== want || X.seen.some((c, i) => c.some((v, j) => Math.abs(v - to[i][j]) > .003)), off = R.on ? 1 - X.q : 0;
  if (!moving) X.seen = to;
  pressDraw(k, off, f);
  for (const S of [p.S, p.N]) if (S) pressTex(S.key);
  if (moving) X.raf = requestAnimationFrame(pressStep);
  else if (off > .02 && !calm && !X.later && X.inView) X.later = setTimeout(() => { X.later = 0; X.seed = (X.seed + 1) % 97; pressGo(); }, 120); // static, in dots
}
function pressDraw(k, off, f) {
  const X = PRESS, { gl, u, d } = X, T = pressTex(k), slot = (a, b) => Math.min(1, Math.max(0, (X.ink - a) / (b - a))), ez = (x) => 1 - (1 - x) * (1 - x), [ax, ay, aw, ah] = X.art, s = Math.min(aw, ah), bx = ax + (aw - s) / 2, by = ay + ah - s, ar = INKS[k][4];
  const [rx, ry, rw, rh] = X.room, lw = Math.min(rw, rh * ar), lh = lw / ar, lx = rx, ly = ry + rh - lh, L = X.let, id = [k, lw, lh, d].join(' '), landed = ez(slot(.75, 1)), slip = s * (.2 * Math.pow(off, 1.35) + (R.on ? .035 * (1 - landed) : 0));
  if (T && L.key !== id) { L.key = id; L.c.width = Math.min(4096, Math.round(lw * d)); L.c.height = Math.round(L.c.width / ar); L.c.getContext('2d').drawImage(T.l, 0, 0, L.c.width, L.c.height); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, L.t); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, L.c); texWay(gl); gl.activeTexture(gl.TEXTURE0); }
  gl.viewport(0, 0, gl.canvas.width, gl.canvas.height); gl.activeTexture(gl.TEXTURE0); if (T) gl.bindTexture(gl.TEXTURE_2D, T.t);
  const kh = R.band === 'AM' ? 38000 / f : R.band === 'SW' ? 34 : 24, [F, A, B, K] = X.seen, base = Math.max(3.7, Math.min(5.6, s / 86));
  gl.uniform2f(u.R, gl.canvas.width, gl.canvas.height); gl.uniform2f(u.oB, slip, -slip * .4); gl.uniform2f(u.oA, -slip * .8, slip * .3); gl.uniform2f(u.cen, bx + s * .5, by + s * .45);
  gl.uniform1f(u.D, d); gl.uniform1f(u.cell, base * (1 + off * 1.7)); gl.uniform1f(u.noise, Math.pow(off, .8) * .92); gl.uniform1f(u.seed, X.seed); gl.uniform1f(u.lam, kh); gl.uniform1f(u.fade, X.fade); gl.uniform1f(u.reach, X.w * .8);
  gl.uniform4f(u.box, T ? bx : -9999, by, s, 0); gl.uniform4f(u.lb, T ? lx : -9999, ly, lw, lh); gl.uniform4f(u.q1, ...X.words[0]); gl.uniform4f(u.q2, ...X.words[1]); gl.uniform3f(u.roll, ez(slot(0, .5)), ez(slot(.28, .75)), ez(slot(.5, .95)));
  const dark = NIGHT.matches, stock = stockOf(INKS[k], dark); gl.uniform1f(u.night, dark ? 1 : 0);
  for (const [n, c] of [['P', rgbOf(dark ? '#e8dabb' : '#f2e5ca')], ['F', dark ? K : F], ['L', F], ['G', stock], ['Gp', dark ? blend(proofInk(INKS[k], true), rgbOf('#26211f'), .22) : blend(stock, rgbOf('#f2e5ca'), .45)], ['A', A], ['B', B], ['K', K], ['Kg', rgbOf(INKS[k][3])]]) gl.uniform3f(u[n], ...c);
  gl.drawArrays(gl.TRIANGLES, 0, 3); X.dirty = false;
}
// The poster itself can be dragged along to tune, as the dial can.
(() => {
  const s = $('#poster'); let g = null;
  s.addEventListener('pointerdown', (e) => { if (e.button) return; g = { x: e.clientX, f: R.f[R.band], b: R.band, moved: false }; });
  s.addEventListener('pointermove', (e) => { if (!g || g.b !== R.band) return; const dx = e.clientX - g.x; if (!g.moved && Math.abs(dx) < 7) return; if (!g.moved) { g.moved = true; try { s.setPointerCapture(e.pointerId); } catch (err) {} } cancelAnimationFrame(SWEEP); const [a, b] = RANGE[R.band]; R.f[R.band] = clampF(R.band, g.f + dx / Math.max(320, PRESS.w * .8) * (b - a) * .5); drawNeedle(); });
  const up = () => { if (!g) return; const { moved } = g; g = null; if (moved) { afc(); renderPresets(); } }; s.addEventListener('pointerup', up); s.addEventListener('pointercancel', up);
})();
// The volume is a printer's scale of tints, inked as far as it's turned; the tuning knob a star target.
$('#volFace').innerHTML = Array.from({ length: 10 }, (_, i) => `<circle cx="${(5 + i * 5.1 + i * i * .62).toFixed(1)}" cy="15" r="${(1.3 + i * .88).toFixed(2)}"/>`).join('');
const inkVol = () => { const v = Math.round(R.vol * 10); $('#volFace').querySelectorAll('circle').forEach((c, i) => c.classList.toggle('on', i < v)); };
new MutationObserver(inkVol).observe($('#volKnob'), { attributes: true, attributeFilter: ['aria-valuenow'] }); inkVol();
$('#tuneKnob .star').innerHTML = `<path d="${Array.from({ length: 36 }, (_, i) => { const q = (a, r) => `${(60 + r * Math.cos(a)).toFixed(2)} ${(60 + r * Math.sin(a)).toFixed(2)}`, a = i * Math.PI / 18, b = a + Math.PI / 36; return `M60 60L${q(a, 57)}A57 57 0 0 1 ${q(b, 57)}Z`; }).join('')}"/>`;
// The card keeps one height: where what's on next has no room left on it, its line goes.
new MutationObserver(() => { const l = $('#card .links'), n = $('#card .nextup'); if (n && l.scrollHeight > l.clientHeight + 3) n.style.display = 'none'; }).observe($('#card'), { childList: true });
PRESS_UP = true; NIGHT.addEventListener('change', () => { PRESS.seen = null; pressInk(PRESS.key); pressGo(); });
if (pressStart()) {
  const c = $('#sheet'); c.addEventListener('webglcontextlost', (e) => { e.preventDefault(); PRESS.gl = null; }); c.addEventListener('webglcontextrestored', () => { if (pressStart()) pressSize(); });
  new IntersectionObserver(([e]) => { PRESS.inView = e.isIntersecting; if (e.isIntersecting) pressGo(); }).observe(c); new ResizeObserver(pressSize).observe($('#radio')); pressSize();
} else $('#radio').classList.add('nogl');
drawNeedle();

