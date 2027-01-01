// SPDX-License-Identifier: MPL-2.0
// Error reports (docs/faults.md). When the radio fails on somebody's device, this tells a small program of the site's own at
// Cloudflare (listeners/faults.js) what failed, which build it was, and the browser and the system by name. Nothing else goes:
// not an error's own words, which can quote what the page was reading, nor the page's address, nor anything that would tell
// two reports came from one device. The build writes this into the head of the radio's page (tools/ndlib.py, fault_script),
// ahead of the page's own script, so that it also hears of a browser that can't read that script. So it keeps to what browsers
// could read by 2017.
window.FAULT = (() => {
  const TO = __TO__; // the program's address, the site's, which alone reports, and the build (faults, in src/site.json); or null for no reports
  const here = location.origin + location.pathname, ua = navigator.userAgent, told = new Set();
  // The first of these that the browser says it is, with its version where that's asked for.
  const named = (names, other) => { for (const [name, is] of names) { const m = is.exec(ua); if (m) return m[1] ? `${name} ${m[1]}` : name; } return other; };
  const browser = named([['Instagram', /Instagram/], ['Facebook', /FBA[NV]/], ['X', /Twitter/], ['Samsung Internet', /SamsungBrowser\/(\d+)/], ['Opera', /OP[RT]\/(\d+)/], ['Edge', /Edg\w*\/(\d+)/],
    ['Firefox', /(?:Firefox|FxiOS)\/(\d+)/], ['Chrome', /(?:Chrome|CriOS)\/(\d+)/], ['Safari', /Version\/(\d+).*Safari/]], 'another browser');
  const mac = navigator.maxTouchPoints > 1 ? 'iPad' : 'Mac'; // an iPad says it's a Mac, which has no touch screen
  const system = named([['iPhone', /iPhone|iPod/], ['iPad', /iPad/], ['Android', /Android/], ['Windows', /Windows/], ['ChromeOS', /CrOS/], [mac, /Macintosh/], ['Linux', /Linux/]], 'another system')
    + (matchMedia('(display-mode: standalone)').matches ? ' app' : '');
  // Only a listener's radio: not a copy of the site, a search engine's reader or a test's browser, nor one that plays another day.
  const on = !!TO && location.origin === TO.site && !navigator.webdriver && !/bot|crawl|spider|headless|lighthouse/i.test(ua) && !/[?&](at|days|selftest)=/.test(location.search);

  // Each failure once a page, and ten at most. It says whether it told.
  const tell = (kind, what = '') => {
    if (!on || navigator.onLine === false || told.size === 10 || told.has(kind + what)) return false;
    told.add(kind + what);
    fetch(TO.at, { method: 'POST', body: JSON.stringify({ build: TO.build, kind, what, browser, system }), credentials: 'omit', referrerPolicy: 'no-referrer', keepalive: true }).catch(() => {});
    return true;
  };

  // The page's own script failed: what sort of error it was, and the line, column and function it came from, by the error's
  // first step in this page (or the browser's word, for a script it couldn't read). Safari leaves out of a step what comes after
  // a ? or a # in the page's address, and the others don't. With no step in this page it's a script of somebody else's: a browser
  // extension's, or one that an app adds to what it shows.
  const failed = (error, line) => {
    const steps = String((error && error.stack) || '').split('\n').map((l) => { const i = l.indexOf(here), m = i < 0 ? null : /^(?:[?#]\S*?)?:(\d+:\d+)\)?$/.exec(l.slice(i + here.length).trim()); return m ? [l.slice(0, i), m[1]] : null; }).filter(Boolean);
    const [before, step] = steps[0] || ['', ''], at = line || step; if (!at || parseInt(at, 10) < 5) return; // no script of this page's is so near its top
    const fn = /(?:^|[^\w$ ]|\b(?:async|new) )([\w$]+)[/<]*$/.exec(before.replace(/^\s*at /, '').replace(/( \[as .*)?[ (@]*$/, '')) || [];
    const name = error && /^[A-Z]\w{2,40}$/.test(error.name) ? error.name : 'Error';
    tell(window.SKY ? 'code' : 'start', `${name} at ${at}${fn[1] ? ` in ${fn[1]}` : ''}`);
  };
  addEventListener('error', (e) => { if (e instanceof ErrorEvent && String(e.filename).split(/[?#]/)[0] === here && e.lineno) failed(e.error, `${e.lineno}:${e.colno}`); });
  addEventListener('unhandledrejection', (e) => failed(e.reason));

  // No radio after a minute, not counting any the page was put away for.
  let s = 0;
  const wait = setInterval(() => {
    if (window.SKY || ++s === 60) clearInterval(wait);
    if (s === 60) { const note = document.getElementById('wait'); tell('late', note && !note.hidden ? 'its schedule' : ''); }
  }, 1000);
  return tell;
})();
