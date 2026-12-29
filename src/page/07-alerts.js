// src/page/07-alerts.js, part of the page's own script (audit M9): the emergency alerts on 840, a month's test or a warning of 1999, which break into the program.
// SPDX-License-Identifier: MPL-2.0
/* The emergency alerts (docs/alerts.md; Matt's idea and call, 29 Dec 2026). An alert breaks into whatever its station has
   on: the program goes silent and runs on under it, so when the alert is over it comes back where it has got to, as on a
   live station, and no schedule moves. It's played as the soft legal ID is, and by the same code (softTick): a voice of
   its own over the program, set on the audio clock ahead of time, or from the second player on an iPhone, where the
   program's own is muted while it's heard. A recording that isn't here in time never silences anything. Tuned in
   partway, the alert is joined where it has got to. */
const ALERTS = JSON.parse(document.getElementById('alerts').textContent); // tools/alerts.py, by station: at, when it airs; end, where its sound does; f, its file; t, its title; d, its day in 1999; u, its bulletin (a test has none)
const ALERT_DOWN = 0.015, ALERT_UP = 0.05; // the program's cut and its return: time constants (s)
// The station's alert under way, or due within the minute, as softNext gives a legal ID.
function alertNext(S, now) {
  const a = (ALERTS[S.key] || []).find((x) => x.at < now + 60 && x.at + x.end > now);
  return a ? { at: a.at, key: S.key + ':alert:' + a.at, title: a.t, alert: a, take: { id: 'alert', file: a.f, end: a.end } } : null;
}
// The alert being heard, or null: one in the mix from its moment on, one on the second player once that has begun.
let ALERTED = null; // the one last told of (alertTurn)
const alerting = () => { const x = SOFT.on; return x && x.alert && (x.src ? nowS() >= x.at : x.heard) ? x.alert : null; };
// What the card, the tab, the lock screen and a report say while one is: never without the year, and that a warning isn't
// for today comes first, as a card with little room cuts a line's end off.
const alertWords = (a) => ({ kick: 'Emergency Alert System · ' + a.d, title: a.t, line: a.u ? 'Not a warning for today. It’s from that day.' : 'The radio’s own test, not part of the real system. Stations ran one every month in 1999.' });
// What the station has on: the alert, or the item given, as describe says it.
const onNow = (S, seg) => { const a = S === TUNED && alerting(); return a ? alertWords(a) : describe(S, seg); };
// One has begun, or ended (a null): the lock screen and a screen reader are told, and the card is drawn again.
function alertTurn(S, a) {
  const seg = PLAY.S === S && PLAY.seg, w = a && alertWords(a);
  if (a || seg) $('#sr').textContent = S.call + ' ' + S.fRest + ': ' + (a ? [w.kick, a.t, w.line].join('. ') : describe(S, seg).title);
  if (seg) setMediaSession(S, seg);
  render();
}
