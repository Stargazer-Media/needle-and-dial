// SPDX-License-Identifier: MPL-2.0
// The radio's error reports (docs/faults.md): how often each thing has failed on listeners' devices, day by day. A report says
// which build of the site it was, what failed, and the browser and the system by name (src/faults.js, in the radio's page).
// This adds one to a count and forgets the rest. It never looks at the address a report came from, and keeps the day, not the
// hour. After a month a day's counts are gone.
import { DurableObject } from 'cloudflare:workers';

const SITE = 'https://needleanddial.com'; // url, in src/site.json
// What a report can say. Anybody can write a program that sends one, and the counts can be read by all, so there's no room in
// one for words of a sender's own but in a recording's name, and tools/faults.py passes on only those that the site plays.
const PLACE = /^[A-Z]\w{2,40} at \d{1,6}:\d{1,6}( in [\w$]{1,40})?$/; // TypeError at 1834:52 in onAir: in the built page
const WHAT = {
  start: PLACE, code: PLACE, // the page's own script failed: before the radio was up, and after
  late: /^(its schedule)?$/, // no radio a minute after the page was opened, and what it was waiting for, if that's known
  file: /^[a-z]{1,10}$/, // one of the site's own files isn't there
  sound: /^[a-z]{1,10} \w{1,40}$/, // the browser wouldn't make or play one of the site's own sounds
  recording: /^[a-z0-9]{1,16} \d [\w.-]{1,120}\/[^\p{Cc}]{1,300}$/u, // a station, the browser's number for why, and the Archive's file
  archive: /^$/, slow: /^$/, locked: /^$/, // the Archive out of reach; a recording that never came; no sound with the screen locked
};
const WITH = {
  build: /^[0-9a-f]{7,12}\+?$/,
  browser: /^(Chrome|Edge|Firefox|Opera|Safari|Samsung Internet|Facebook|Instagram|X|another browser)( \d{1,4})?$/,
  system: /^(Android|ChromeOS|iPad|iPhone|Linux|Mac|Windows|another system)( app)?$/,
};

export async function faults(request, env) {
  const book = () => env.FAULTS.get(env.FAULTS.idFromName('faults'));
  if (request.method === 'GET') return Response.json(await book().read());
  const size = Number(request.headers.get('Content-Length'));
  if (request.method !== 'POST' || request.headers.get('Origin') !== SITE || !(size > 0 && size <= 1000)) return new Response(null, { status: 403 });
  let r; try { r = JSON.parse(await request.text()); } catch (e) {}
  const good = r && typeof r.what === 'string' && Object.hasOwn(WHAT, r.kind) && WHAT[r.kind].test(r.what) && Object.entries(WITH).every(([k, is]) => typeof r[k] === 'string' && is.test(r[k]));
  if (good) await book().add(r.build, r.kind, r.what, r.browser, r.system);
  return new Response(null, { status: good ? 204 : 400, headers: { 'access-control-allow-origin': SITE } });
}

export class Faults extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.sql = ctx.storage.sql; this.length = env.DAY * 1000; this.most = env.REPORTS; this.kept = env.KEPT; // in wrangler.jsonc
    this.sql.exec('CREATE TABLE IF NOT EXISTS faults (day INTEGER, build TEXT, kind TEXT, what TEXT, browser TEXT, system TEXT, n INTEGER, PRIMARY KEY (day, build, kind, what, browser, system)) WITHOUT ROWID');
    this.sql.exec('CREATE TABLE IF NOT EXISTS days (day INTEGER PRIMARY KEY, n INTEGER)');
  }
  today() { return Math.floor(Date.now() / this.length); } // days since 1970 began, in Greenwich

  // The days' own count holds a day to so many reports: the listener count is stopped too if the account's allowance is used up.
  async add(...report) {
    const day = this.today(), [{ n } = { n: 0 }] = this.sql.exec('SELECT n FROM days WHERE day = ?', day).toArray();
    if (n >= this.most) return;
    this.sql.exec('INSERT INTO days VALUES (?, 1) ON CONFLICT (day) DO UPDATE SET n = n + 1', day);
    this.sql.exec('INSERT INTO faults VALUES (?, ?, ?, ?, ?, ?, 1) ON CONFLICT (day, build, kind, what, browser, system) DO UPDATE SET n = n + 1', day, ...report);
    if (!n) await this.ctx.storage.setAlarm((day + 1) * this.length);
  }
  // As each day ends, those whose time is up go.
  async alarm() {
    const day = this.today();
    for (const t of ['faults', 'days']) this.sql.exec(`DELETE FROM ${t} WHERE day <= ?`, day - this.kept);
    if (this.sql.exec('SELECT day FROM days LIMIT 1').toArray().length) await this.ctx.storage.setAlarm((day + 1) * this.length);
  }

  // All of it, newest first, as of a minute ago at most, so that asking again and again reads nothing again.
  read() {
    if (!this.copy || Date.now() - this.copy.at > this.length / 1440) this.copy = { at: Date.now(), days: this.sql.exec('SELECT * FROM days ORDER BY day DESC').toArray(), faults: this.sql.exec('SELECT * FROM faults ORDER BY day DESC LIMIT 5000').toArray() };
    return { days: this.copy.days, faults: this.copy.faults };
  }
}
