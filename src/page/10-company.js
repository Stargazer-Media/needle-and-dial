// src/page/10-company.js, part of the page's own script (audit M9): how many are hearing the station with you.
// SPDX-License-Identifier: MPL-2.0
// The listener count (docs/listeners.md). While the radio is on it holds a connection to a small program of the site's own
// at Cloudflare (listeners/worker.js), says which station it's on, and is told how many radios are on that station, itself
// among them, each time that changes. The ticket says so when there's someone else (render): never a bare one, and never
// more than there are. Nothing waits for it. Where it's blocked, full or gone, the radio plays on and says nothing of it.
const COMPANY = __LISTENERS__; // the program's address, and the site's, which alone it answers (listeners, in src/site.json); or null for no count
const WITH = { ws: null, at: '', since: 0, said: '', n: 0, beat: 0, heard: 0, next: 0, tries: 0, told: 0 }; // times in seconds, by nowS: it goes on while a device sleeps
// The program also keeps each station's totals for each hour, the ratings book (docs/ratings.md): how long it was listened to and
// how many times somebody tuned it in. So a radio says whether it has just been tuned in, or says so again on a connection made
// anew. The owner's own, which the book's page marks, says neither, and is left out of it.
const OWN = 'needle-dial.own', owners = () => { try { return !!localStorage.getItem(OWN); } catch (e) { return false; } };
addEventListener('storage', (e) => { if (e.key === OWN) WITH.said = ''; }); // marked while the radio's on: it says its station over
// From every tick, and when the power goes off. A station is told of a radio that has stayed ten seconds, so a dial on its
// way past counts nowhere, and that it has gone as soon as it has, or as the phone has paused it.
function company() {
  if (!COMPANY || location.origin !== COMPANY.site) return;
  const t = nowS(), at = R.on && TUNED && !A.held && !A.blocked ? TUNED.key : '', { ws } = WITH;
  if (at !== WITH.at) { WITH.at = at; WITH.since = t; }
  const say = at && t - WITH.since >= 10 ? at : '';
  if (!R.on) { if (ws) { apart(); ws.close(); } return; }
  if (!ws) { if (say && t >= WITH.next) together(t); return; }
  if (t - WITH.heard > 150) { lost(t); ws.close(); return; } // not a word from it, not even back to the one a minute below: the connection's dead, or never came
  if (ws.readyState !== 1) return;
  if (say !== WITH.said) {
    WITH.said = say; WITH.n = 0; ws.send(say && !owners() ? `${say} ${WITH.told === WITH.since ? 'again' : 'new'}` : say);
    if (say) WITH.told = WITH.since;
  }
  if (t - WITH.beat >= 60) { WITH.beat = t; ws.send('here'); } // still here: it lets go of a radio it hasn't heard from in two and a half minutes
}
function apart() { WITH.ws = null; WITH.said = ''; WITH.n = 0; }
// A connection that fails, or ends by itself, is asked for again: in five seconds, then less and less often, and not by everyone at once.
function lost(t) { apart(); WITH.next = t + [5, 20, 60, 300, 900][Math.min(WITH.tries++, 4)] * (1 + Math.random() / 2); }
function together(t) {
  let ws;
  try { ws = new WebSocket(COMPANY.at); } catch (e) { WITH.next = Infinity; dlog('no listener count: ' + e.name); return; }
  WITH.ws = ws; WITH.heard = WITH.beat = t;
  ws.onopen = () => { if (WITH.ws === ws) company(); };
  ws.onclose = () => { if (WITH.ws === ws) lost(nowS()); };
  ws.onmessage = (e) => {
    if (WITH.ws !== ws) return;
    WITH.heard = nowS(); WITH.tries = 0;
    const [S, n] = String(e.data).split(' '); if (S === WITH.said && n > 0) WITH.n = +n; // not the last station's, still on its way
  };
}
// On the ticket, at the end of its first line: a stroke for each radio, every fifth across the four before it, as a tally is
// kept by hand, and how many that makes. From twenty-six on it's the number alone, and so it is where a tally has no room
// beside what the line says (the style). A stroke is struck as someone tunes in.
const LEAN = [[0, .6], [.5, -.4], [-.3, .5], [.4, .2]]; // no two strokes of a hand's are quite alike
function tally(n, struck) {
  let x = 3, out = ''; // room at the left for the first fifth's end
  for (let i = 0; i < n; i++) {
    const [a, b] = LEAN[(i * 3 + Math.floor(i / 5)) % 4], five = i % 5 === 4;
    out += `<path pathLength="1"${struck && i === n - 1 ? ' class="struck"' : ''} d="${five ? `M${(x - 20).toFixed(1)} 11.5L${(x - .8).toFixed(1)} 3.5` : `M${(x + a).toFixed(1)} 1.5L${(x + b).toFixed(1)} 13.5`}"/>`;
    x += five ? 4.6 : 4.5;
  }
  const w = (n % 5 ? x - 2.8 : x - 4.4).toFixed(1);
  return `<i><svg viewBox="0 0 ${w} 15" width="${w}" height="15" aria-hidden="true">${out}</svg></i>`;
}
function showCompany() {
  const el = $('#pWith'), n = TUNED && WITH.said === TUNED.key && WITH.n > 1 ? WITH.n : 0, had = +el.dataset.n || 0;
  if (n === had) return;
  el.dataset.n = n; el.innerHTML = n ? `${n > 25 ? '' : tally(n, had && n > had)}<span>${n.toLocaleString()} listening</span>` : '';
  el.title = n ? `You and ${n > 2 ? `${n - 1 < COUNT.length ? COUNT[n - 1].toLowerCase() : (n - 1).toLocaleString()} others` : 'one other'} are hearing this right now` : '';
}
