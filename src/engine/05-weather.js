// SPDX-License-Identifier: MPL-2.0
// src/engine/05-weather.js, part of the schedule engine (src/engine.js): the stations' period weather: which report a
// station gives, and where in its hours.
//
// The owner's calls of 27 Dec 2026 (docs/weather.md): a station gives the weather of its own city, on the same date in the year
// one of its shows comes from, as WEMP's news and weather go by Art Bell's 1999; about once an hour where there's room, to
// fill between shows, and on a station whose shows run an hour or more whenever it's convenient. A report is written for
// its day, so a station repeats the day's, in its own announcer's voice, the day turning at midnight in its city (zone, in
// the station table). WEMP's and KOTW's weather goes with their news (06-talk.js), and 6925 has no city to give it for.
//
// A report opens a stretch of fill, right after the show before it, where the stretch has room, none has aired yet in that
// hour of the clock, and the last was WX_APART before. What fills the stretch takes what's left of it, so every show
// starts when it would have without the weather. A station of records has no stretches of fill, so each of its hours is
// packed short by the report, which goes between two records, before the sweeper nearest the half hour (buildWeek).
// Mission Control's stretches are filled over again around it (feedWeather). A report's slot runs WX_TAIL past its voice,
// and to the end of the stretch where less than WX_SOAK would be left, too little to play the interval signal for.
const WX_APART = 40 * 60, WX_TAIL = 0.5, WX_SOAK = 5;
// The date in a station's city at moment t. Its clock changes at its own 2 AM, so a city some hours behind New York changes
// that much later: on 14 March 2027 San Francisco is four hours behind until then, and its 11 PM is still the 13th (the
// nightly rehearsal, tools/rehearse.py, found a report of the wrong day there, 29 Dec 2026).
const cityDay = (S, t) => { const behind = Math.max(0, ZONES.indexOf(S.zone)) * HOUR; return new Date((t + easternOffset(t - behind) * 60 - behind) * 1000).toISOString().slice(0, 10); };
// A station's reports for a week, one after another: (s, room) is the one to air at second s of the week in a stretch with
// that much room, or null: none due, none written, or no room. It airs once it's given. Null for a station, or a week,
// without any.
function weatherFor(S, week, P) {
  const W = P.weather && P.weather[S.key];
  if (!W) return null;
  let hour = -1, last = -Infinity;
  return (s, room) => {
    const h = Math.floor(s / HOUR), day = cityDay(S, weekStart(week) + s), x = W[day];
    if (!x || h === hour || s - last < WX_APART) return null;
    const d = Math.ceil(x.end + (S.quindar ? Q_PRE + Q_POST : WX_TAIL));
    if (d > room) return null;
    hour = h; last = s;
    return { k: 'news', nw: S.key + '-wx', nf: x.nf, ne: x.end, ns: x.as, dy: day, d: room - d < WX_SOAK ? room : d };
  };
}
// Mission Control's week with its reports. Its passes are built whole and shared by the two weeks either side of a Monday
// (06-feed.js feedPass), so its fill can't make room as it goes: instead each stretch of short pieces a report opens is
// filled over again, from its own pieces and those that air nowhere near it. A stretch at the week's edge, which the next
// week's or the last's goes on with, stays as it is.
function feedWeather(S, week, P, segs) {
  const wx = weatherFor(S, week, P);
  if (!wx) return segs;
  const short = (g) => g.k === 'clip' || g.k === 'interval', key = (g) => g.id + '/' + g.f, out = [], aired = new Map();
  const mark = (g) => { if (g.k === 'clip') aired.set(key(g), (aired.get(key(g)) || []).concat(g.s)); };
  segs.forEach(mark);
  for (let i = 0; i < segs.length;) {
    let j = i;
    while (j < segs.length && short(segs[j])) j++;
    if (j === i) { out.push(segs[i++]); continue; }
    const run = segs.slice(i, j), s = run[0].s, end = run[run.length - 1].s + run[run.length - 1].d, g = i > 0 && j < segs.length ? wx(s, end - s) : null;
    i = j;
    if (!g) { out.push(...run); continue; }
    let t = s;
    const push = (o, d) => { out.push(Object.assign({}, o, { s: t, d })); t += d; }, own = run.filter((x) => x.k === 'clip'), mine = new Set(own.map(key));
    push(g, g.d);
    const pool = new Pool(own.concat((P.mshort || []).filter((x) => !mine.has(key(x)) && !(aired.get(key(x)) || []).some((a) => Math.abs(a - s) < SPACE))), null, true);
    const used = new Set();
    for (let k = 0; k < 3 && end - t >= 15; k++) { // as a slot's short pieces are packed (06-feed.js feedSlot)
      const idx = pool.closest(end - t, pool.a.length, used);
      if (!idx.length) break;
      for (const x of pool.use(idx)) { used.add(tkey(x)); push(x, x.d); if (!mine.has(key(x))) mark(out[out.length - 1]); }
    }
    if (end > t) push({ k: 'interval' }, end - t);
  }
  return out;
}
