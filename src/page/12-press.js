// src/page/12-press.js, part of the page's own script (audit M9): the press: the station's poster, printed live behind the first screen, and the inks the page takes from it.
// SPDX-License-Identifier: MPL-2.0
/* ---------- The press ---------- */
// Every station is a poster in four inks (src/stations.json, inks): its ground, its two colours and its key ink, the dark
// one. Its picture is three plates, how much of each ink goes where, and its call letters an outline (posters/, made by
// tools/posters.py); the press lays them down as three screens of dots, on paper cut out of the ground. Tuning is the
// register: on a station the plates land on each other, and between stations they slide apart and the dots break up into
// static. Power runs it: off, the sheet is a first proof, the key plate alone on a pale stock of the poster's ground, and
// switched on, the ground and the colours roll on one after another. A device in its dark setting gets the night print:
// the key ink is the ground. It draws only while something moves, and nothing with the sheet out of sight.
const STOCK = TABLE.print, NIGHT = matchMedia('(prefers-color-scheme: dark)');
const rgbOf = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255), hexOf = (c) => '#' + c.map((v) => Math.round(v * 255).toString(16).padStart(2, '0')).join('');
const blend = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);
// A station's inks as they're used now, by day or by night: the ground, what letters the page on it, the paper, the two
// colours and the key ink, the ground the call letters fade to by night, and the proof's own ground and ink.
function inksOf(S) {
  const dark = NIGHT.matches, [own, first, second, key] = S.inks.map(rgbOf), paper = rgbOf(dark ? STOCK.night : STOCK.paper), ink = dark ? blend(own, paper, STOCK.lift) : key;
  return { dark, own, first, second, key, paper, ink, ground: dark ? key : own, proof: dark ? blend(key, [.12, .1, .09], .55) : blend(own, paper, .5), proofInk: dark ? blend(ink, paper, .25) : key };
}
// The sheet's one shader. By day an ink darkens what it's laid on; by night, off the cut paper, it covers it.
const PRESS_FS = `precision highp float;
uniform vec2 size,slideA,slideB,mid;uniform float dpr,cell,noise,seed,wave,foot,reach,night;
uniform vec4 art,call,hush1,hush2;uniform vec3 roll,paper,ground,proof,proofPaper,inkA,inkB,inkK,proofK,own;uniform sampler2D plates,letters;
float calm=1.;
float hash(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
vec4 plate(vec2 p){vec2 t=(p-art.xy)/art.z;if(t.x<0.||t.y<0.||t.x>1.||t.y>1.)return vec4(0.);vec4 c=texture2D(plates,t);return vec4(c.rgb*c.a,c.a);}
float letter(vec2 p){vec2 t=(p-call.xy)/call.zw;if(t.x<0.||t.y<0.||t.x>1.||t.y>1.)return 0.;return texture2D(letters,t).a;}
float dots(float ink,float turn,vec2 p,float c,float n,float s){float a=cos(turn),b=sin(turn);vec2 q=vec2(p.x*a+p.y*b,p.y*a-p.x*b)/c;
 ink=mix(ink,pow(hash(floor(q+.5)+s),2.2)*.8,n)*calm;
 float th=.5-.25*(cos(q.x*6.28318)+cos(q.y*6.28318)),e=1.7/(c*dpr);return clamp((ink*1.06-.03-th)/e+.5,0.,1.)*step(.015,ink);}
float hush(vec2 p,vec4 q){vec2 d=max(max(q.xy-p,p-q.xy-q.zw),0.);return smoothstep(0.,34.,length(d));}
vec3 lay(vec3 c,vec3 ink,float d,float cut,vec3 off){vec3 m=c*(1.-d*(1.-ink/paper));return mix(m,mix(mix(c,off,d),m,cut),night);}
float laid(float w,vec2 p){return clamp((w*1.5-p.x/size.x*dpr-.1)/.32,0.,1.);}
void main(){
 vec2 p=vec2(gl_FragCoord.x,size.y-gl_FragCoord.y)/dpr,g=p-mid;vec4 o=plate(p),a=plate(p-slideA),b=plate(p-slideB);float m=letter(p),cut=max(o.a,m),r=length(g);
 float up=step(p.y,foot+60.),n=noise*up,flood=dots(laid(roll.x,p),.6,p,16.,0.,0.);
 vec3 c=mix(mix(proof,ground,flood),mix(proofPaper,paper,flood),cut);
 float ring=clamp((.5+.5*cos(r*6.28318/wave))*1.5-.62,0.,1.)*.55*clamp(1.25-r/reach,0.,1.)*(1.-smoothstep(foot,foot+90.,p.y));
 c*=1.-dots(ring*flood*(1.-cut),.38,g,cell*1.25,0.,0.)*(1.-(ground*.82+inkA*.18)/max(ground,vec3(.01)));
 float la=letter(p-slideA)*(1.-a.a),lb=letter(p-slideB)*(1.-b.a),y=clamp((p.y-call.y)/call.w,0.,1.);
 calm=mix(1.,hush(p,hush1)*hush(p,hush2),min(1.,noise*1.5));
 float dB=dots(max(b.g,lb*smoothstep(.12,.92,y)*(1.-night))*laid(roll.y,p),1.309,g,cell,n,seed*3.)*up;
 float dA=dots(max(a.r,la*mix(1.,.3+.75*smoothstep(0.,.8,y),night))*laid(roll.z,p),.2618,g,cell,n,seed*7.)*up;
 float one=o.b*.75+o.r*.5+o.g*.34+o.a*.045,dK=dots(max(mix(one,o.b,roll.z),m*(1.-o.a)*(1.-night)*mix(.9,.2*smoothstep(.45,1.,y),roll.z)),.7854,g,cell*.86,n*.75,seed*11.)*up;
 c=lay(c,inkB,dB,cut,inkB);c=lay(c,inkA,dA,cut,inkA);c=lay(c,mix(proofK,inkK,flood),dK,cut,mix(own,ground,.25));
 gl_FragColor=vec4(c+(hash(floor(gl_FragCoord.xy/max(1.,dpr))+.5)-.5)*.022,1.);}`;
const PRESS = { up: false, gl: null, at: {}, key: '', q: 1, power: 0, seen: null, t: 0, raf: 0, later: 0, plates: new Map(), type: null, near: true, seed: 0, said: '' };
// Which poster is on the press at a frequency, its neighbour that way, and how near register it is: 1 on the station, 0
// half way to the next.
function proofAt(b, f) {
  const L = bandStations(b).sort((p, q) => p.f - q.f); if (!L.length) return null;
  const S = L.reduce((x, y) => (Math.abs(y.f - f) < Math.abs(x.f - f) ? y : x)), up = f > S.f, N = L.filter((x) => (up ? x.f > S.f : x.f < S.f)).reduce((x, y) => (!x || Math.abs(y.f - S.f) < Math.abs(x.f - S.f) ? y : x), null);
  const half = N ? Math.abs(N.f - S.f) / 2 : Math.max(1e-6, Math.abs(RANGE[b][up ? 1 : 0] - S.f)), w = b === 'AM' ? 14 : b === 'SW' ? 25 : .32, off = Math.abs(f - S.f);
  return { S, N, q: 1 - Math.min(1, Math.max(0, off - w * .3) / Math.max(half - w * .3, w * .5)), t: N ? Math.min(.5, off / half / 2) : 0 };
}
// A station's plates and its call letters, asked for as the dial comes near it, and kept.
function platesOf(key) {
  const have = PRESS.plates.get(key); if (have) return have.tex ? have : null;
  const o = { tex: null, img: new Image(), call: new Image() }; PRESS.plates.set(key, o);
  const load = (im, src) => new Promise((ok, no) => { im.onload = ok; im.onerror = no; im.src = 'posters/' + src; });
  Promise.all([load(o.img, key + '-plates.webp'), load(o.call, key + '-call.svg')]).then(() => { if (PRESS.gl) { o.tex = PRESS.gl.createTexture(); takeTexture(o.tex, o.img); pressGo(); } else PRESS.plates.delete(key); }, () => { dlog(`${key}'s poster didn't load`); setTimeout(() => PRESS.plates.delete(key), 30000); });
  return null;
}
function takeTexture(tex, from) {
  const { gl } = PRESS; gl.bindTexture(gl.TEXTURE_2D, tex); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, from);
  for (const [k, v] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
}
function pressReady() {
  const gl = $('#sheet').getContext('webgl', { alpha: false, antialias: false, powerPreference: 'low-power' }); if (!gl) return false;
  const p = gl.createProgram();
  for (const [t, s] of [[gl.VERTEX_SHADER, 'attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}'], [gl.FRAGMENT_SHADER, PRESS_FS]]) { const h = gl.createShader(t); gl.shaderSource(h, s); gl.compileShader(h); if (!gl.getShaderParameter(h, gl.COMPILE_STATUS)) { dlog('the press: ' + gl.getShaderInfoLog(h)); return false; } gl.attachShader(p, h); }
  gl.linkProgram(p); gl.useProgram(p); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  const a = gl.getAttribLocation(p, 'a'); gl.enableVertexAttribArray(a); gl.vertexAttribPointer(a, 2, gl.FLOAT, false, 0, 0);
  for (let i = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS) - 1; i >= 0; i--) { const { name } = gl.getActiveUniform(p, i); PRESS.at[name] = gl.getUniformLocation(p, name); }
  gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE); gl.uniform1i(PRESS.at.plates, 0); gl.uniform1i(PRESS.at.letters, 1);
  Object.assign(PRESS, { gl, type: { tex: gl.createTexture(), c: document.createElement('canvas'), id: '' } }); PRESS.plates.clear(); return true;
}
// Where the poster's parts are on the sheet: the page's own boxes for them, so the style decides the layout.
function pressSize() {
  const s = $('#radio'), c = $('#sheet'), w = s.clientWidth, h = s.clientHeight; if (!w || !PRESS.up) return;
  const at = s.getBoundingClientRect(), of = (sel) => { const r = $(sel).getBoundingClientRect(); return [r.left - at.left, r.top - at.top, r.width, r.height]; }, d = Math.min(2, devicePixelRatio || 1, Math.sqrt(6e6 / (w * h)));
  c.width = Math.round(w * d); c.height = Math.round(h * d);
  const mark = of('.mark'), line = of('header.top'), num = of('#num'); if (w < 600) num[2] = Math.min(num[2], 128); // what's written on the poster, which the static keeps off
  Object.assign(PRESS, { w, h, d, art: of('#art'), room: of('#room'), foot: of('#dial')[1] - 34, words: [$('header.top .sub').offsetHeight ? [mark[0], mark[1], line[2], line[1] + line[3] - mark[1]] : mark, num] }); pressGo();
}
// The page's own ink follows the poster's: its ground, its lettering, its two colours, and the browser's own bars where they take one.
function pressInk(S, on = R.on) {
  const id = [S.key, on, NIGHT.matches].join(' '), r = document.documentElement.style; if (PRESS.said === id) return; PRESS.said = id;
  const k = inksOf(S), ground = hexOf(on ? k.ground : k.proof), ink = hexOf(on ? k.ink : k.proofInk);
  for (const [name, c] of [['--flood', ground], ['--key', ink], ['--ia', on ? hexOf(k.first) : ink], ['--ib', on ? hexOf(k.second) : ink]]) r.setProperty(name, c);
  for (const m of document.querySelectorAll('meta[name="theme-color"]')) m.content = ground;
}
// A browser without WebGL shows the poster printed beforehand, on its own ground whether the set is on or off, and its
// call letters in the key ink.
function pressFlat() { const p = proofAt(R.band, R.f[R.band]); if (!p) return; pressInk(p.S, true); $('#art').style.backgroundImage = `url(posters/${p.S.key}${NIGHT.matches ? '-night' : ''}.webp)`; $('#room').style.maskImage = $('#room').style.webkitMaskImage = `url(posters/${p.S.key}-call.svg)`; }
function pressGo() { if (!PRESS.up) return; if (!PRESS.gl) return pressFlat(); if (!PRESS.raf && PRESS.near) PRESS.raf = requestAnimationFrame(pressStep); }
function pressStep(t) {
  const X = PRESS, dt = Math.min(.05, Math.max(.001, (t - X.t) / 1000 || .016)); X.raf = 0; X.t = t; if (!X.w) return;
  const f = R.f[R.band], p = proofAt(R.band, f); if (!p) return;
  const calm = CALM.matches, ease = (s) => (calm ? 1 : 1 - Math.exp(-dt / s)), want = R.on ? p.q : 1, goal = R.on ? 1 : 0, k = inksOf(p.S), n = p.N && inksOf(p.N);
  if (p.S.key !== X.key) { X.q = X.key && R.on ? Math.min(X.q, .1) : want; X.key = p.S.key; }
  pressInk(p.S);
  X.q = want < X.q ? want : X.q + (want - X.q) * ease(.1); if (want - X.q < .004) X.q = want; // out of register at once, back into it as a plate settles
  X.power = calm ? goal : goal ? Math.min(1, X.power + dt / 1.5) : Math.max(0, X.power - dt / .45);
  const to = [n ? blend(k.ground, n.ground, p.t * p.t * 2) : k.ground, k.first, k.second, k.key, k.own]; // half way to the next station, half way to its ground
  X.seen = X.seen && X.power > 0 ? X.seen.map((c, i) => blend(c, to[i], ease(.13))) : to;
  const moving = X.power !== goal || X.q !== want || X.seen.some((c, i) => c.some((v, j) => Math.abs(v - to[i][j]) > .003)), off = R.on ? 1 - X.q : 0; if (!moving) X.seen = to;
  pressDraw(p.S, k, off, f); if (p.N) platesOf(p.N.key);
  if (moving) X.raf = requestAnimationFrame(pressStep);
  else if (off > .02 && !calm && !X.later && X.near) X.later = setTimeout(() => { X.later = 0; X.seed = (X.seed + 1) % 97; pressGo(); }, 120); // the static moves, eight times a second
}
function pressDraw(S, k, off, f) {
  const X = PRESS, { gl, d, type } = X, T = platesOf(S.key), roll = (a, b) => { const x = 1 - Math.min(1, Math.max(0, (X.power - a) / (b - a))); return 1 - x * x; }; // each ink's turn as the power comes up
  const [ax, ay, aw, ah] = X.art, s = Math.min(aw, ah), x = ax + (aw - s) / 2, y = ay + ah - s, [rx, ry, rw, rh] = X.room, ratio = T ? T.call.naturalWidth / T.call.naturalHeight : 4, lw = Math.min(rw, rh * ratio), lh = lw / ratio;
  const slip = s * (.2 * Math.pow(off, 1.35) + (R.on ? .035 * (1 - roll(.75, 1)) : 0)), id = [S.key, lw, d].join(' '), one = (n, v) => gl.uniform1f(X.at[n], v), two = (n, ...v) => gl.uniform2f(X.at[n], ...v), three = (n, v) => gl.uniform3f(X.at[n], ...v), four = (n, v) => gl.uniform4f(X.at[n], ...v);
  if (T && type.id !== id) { type.id = id; type.c.width = Math.min(4096, Math.round(lw * d)); type.c.height = Math.max(1, Math.round(type.c.width / ratio)); type.c.getContext('2d').drawImage(T.call, 0, 0, type.c.width, type.c.height); gl.activeTexture(gl.TEXTURE1); takeTexture(type.tex, type.c); } // the call letters, at the size they're shown
  gl.activeTexture(gl.TEXTURE0); if (T) gl.bindTexture(gl.TEXTURE_2D, T.tex);
  gl.viewport(0, 0, gl.canvas.width, gl.canvas.height); two('size', gl.canvas.width, gl.canvas.height); two('mid', x + s * .5, y + s * .45); two('slideA', -slip * .8, slip * .3); two('slideB', slip, -slip * .4);
  one('dpr', d); one('cell', Math.max(3.7, Math.min(5.6, s / 86)) * (1 + off * 1.7)); one('noise', Math.pow(off, .8) * .92); one('seed', X.seed); one('foot', X.foot); one('reach', X.w * .8); one('night', k.dark ? 1 : 0);
  one('wave', S.band === 'AM' ? 38000 / f : S.band === 'SW' ? 34 : 24); // its transmitter's waves, closer together up the AM dial as they are in the air
  four('art', [T ? x : -9999, y, s, 0]); four('call', [T ? rx : -9999, ry + rh - lh, lw, lh]); four('hush1', X.words[0]); four('hush2', X.words[1]); three('roll', [roll(0, .5), roll(.28, .75), roll(.5, .95)]);
  const [ground, first, second, key, own] = X.seen;
  for (const [n, c] of [['paper', k.paper], ['ground', ground], ['own', own], ['proof', k.proof], ['proofPaper', k.dark ? blend(k.proofInk, [.15, .13, .12], .22) : blend(k.proof, k.paper, .45)], ['inkA', first], ['inkB', second], ['inkK', key], ['proofK', k.key]]) three(n, c);
  gl.drawArrays(gl.TRIANGLES, 0, 3);
}
// The poster tunes too: dragged along, it goes half as far as the dial would.
(() => {
  const s = $('#poster'); let g = null;
  s.addEventListener('pointerdown', (e) => { if (!e.button) g = { x: e.clientX, f: R.f[R.band], b: R.band, moved: false }; });
  s.addEventListener('pointermove', (e) => {
    if (!g || g.b !== R.band) return; const dx = e.clientX - g.x, [a, b] = RANGE[g.b];
    if (!g.moved) { if (Math.abs(dx) < 7) return; g.moved = true; try { s.setPointerCapture(e.pointerId); } catch (err) {} }
    cancelAnimationFrame(SWEEP); R.f[g.b] = clampF(g.b, g.f + dx / Math.max(320, s.clientWidth * .8) * (b - a) * .5); drawNeedle();
  });
  const end = () => { if (!g) return; const { moved } = g; g = null; if (moved) { afc(); renderPresets(); } };
  s.addEventListener('pointerup', end); s.addEventListener('pointercancel', end);
})();
function startPress() {
  const c = $('#sheet'); PRESS.up = true;
  NIGHT.addEventListener('change', () => { PRESS.seen = null; pressGo(); });
  if (!pressReady()) { PRESS.gl = null; $('#radio').classList.add('nogl'); return pressFlat(); }
  c.addEventListener('webglcontextlost', (e) => { e.preventDefault(); PRESS.gl = null; }); c.addEventListener('webglcontextrestored', () => { if (pressReady()) pressSize(); });
  new IntersectionObserver(([e]) => { PRESS.near = e.isIntersecting; if (PRESS.near) pressGo(); }).observe(c); new ResizeObserver(pressSize).observe($('#radio')); pressSize();
}
