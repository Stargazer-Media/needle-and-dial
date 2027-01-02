// SPDX-License-Identifier: MPL-2.0
// The ratings book (docs/ratings.md): for each hour and each station, how long it was listened to, how many times somebody
// tuned it in, and the most listeners it had at once. They're totals, and nothing says whose: a radio's time on a station is
// added to the hour's, and that's all that's left of it. Only the owner reads it. It opens with a key, and what's here is the
// key's SHA-256 alone (KEY_SHA256, in wrangler.jsonc), which opens nothing.
const SITE = 'https://needleanddial.com'; // url, in src/site.json
const MANY = 64; // the stations an hour has room for: anybody can write a program that makes some up

export async function book(request, env) {
  const size = Number(request.headers.get('Content-Length')), from = { 'access-control-allow-origin': SITE };
  if (request.method !== 'POST' || request.headers.get('Origin') !== SITE || !(size > 0 && size <= 300)) return new Response(null, { status: 403 });
  let r; try { r = JSON.parse(await request.text()); } catch (e) {}
  if (!r || typeof r.key !== 'string' || await sha(r.key) !== env.KEY_SHA256) return new Response(null, { status: 403, headers: from });
  if (![r.from, r.to].every((x) => Number.isInteger(x) && x >= 0 && x < 1e10)) return new Response(null, { status: 400, headers: from });
  return new Response(await env.DIAL.get(env.DIAL.idFromName('dial')).read(r.from, r.to), { headers: { ...from, 'content-type': 'application/json', 'cache-control': 'no-store' } });
}
const name = (n) => String(n).padStart(10, '0'); // an hour's, in the storage, which has them in order by their digits
const sha = async (s) => [...new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)))].map((b) => b.toString(16).padStart(2, '0')).join('');

// Each hour, by its number (hours since 1970 began, in Greenwich), is one thing in the storage: its stations, and three figures
// for each: the time listened, in ms, the times tuned in and the most at once. '' is all the stations together, for the last of
// them. What's new is written down ten seconds after the first of it, all in one: past 100,000 writes in a day, Cloudflare's
// free plan starts nothing more until the next, and the listener count would stop with this.
export class Book {
  constructor(storage, hour) { this.kv = storage.kv; this.hour = hour; this.open = new Map(); } // hour, in ms
  end(t) { return t - t % this.hour + this.hour; } // of the hour that t is in

  add(t, station, { ms = 0, came = 0, most = 0 }) {
    try {
      const n = Math.floor(t / this.hour), hour = this.open.get(n) || this.kv.get(name(n)) || {}, was = hour[station];
      if (!was && Object.keys(hour).length >= MANY) return;
      const is = was ? [was[0] + ms, was[1] + came, Math.max(was[2], most)] : [ms, came, most];
      if (String(is) === String(was)) return;
      hour[station] = is; this.open.set(n, hour);
      this.pen ??= setTimeout(() => this.write(), 10000);
    } catch (e) {} // the day's allowance is used up, and the listener count does what it can without this
  }
  // Somebody's time on a station goes to each hour it was in.
  heard(station, from, to) { for (let t = from; t < to; t = this.end(t)) this.add(t, station, { ms: Math.min(to, this.end(t)) - t, most: 1 }); }

  write() {
    clearTimeout(this.pen); this.pen = undefined;
    try { for (const [n, hour] of this.open) { this.kv.put(name(n), hour); this.open.delete(n); } } catch (e) {} // and it's tried again with the next that's new
  }
  // The hours from one to another, and the first there is.
  read(from, to) {
    this.write();
    const [first] = this.kv.list({ limit: 1 }), hours = {};
    for (const [n, hour] of this.kv.list({ start: name(from), end: name(to) })) hours[+n] = hour;
    return { first: first ? +first[0] : null, hours };
  }
}
