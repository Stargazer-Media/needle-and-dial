// SPDX-License-Identifier: MPL-2.0
// How many are listening to each station right now (docs/listeners.md): a small program that runs at Cloudflare, as a Worker
// and one Durable Object. A radio that's on holds a connection to it and says which station it's tuned to, and is told how
// many are there, itself among them, each time that changes (src/page/10-company.js). That's all it's told and all it
// knows, and a connection that ends takes what it said with it. What's written down is each station's totals for each hour,
// in the owner's ratings book (book.js). The radio's error reports come to the same program, and are a matter of their own
// (faults.js).
import { DurableObject } from 'cloudflare:workers';
import { Book, book } from './book.js';
import { Faults, faults } from './faults.js';
export { Faults };

const SITE = 'https://needleanddial.com'; // url, in src/site.json
// What a radio says: a station's key (src/stations.json), or nothing as it leaves one. A word after the key puts its listening in
// the ratings book: new for a station just tuned in, and again for the same one said over, on a connection made anew. The
// owner's own radio leaves it out, and so does a page older than the book, whose reader had a privacy policy that said
// nothing was written down.
const SAID = /^(?:([a-z0-9]{1,16})( new| again)?)?$/;

export default {
  async fetch(request, env) {
    const { pathname } = new URL(request.url);
    if (pathname === '/faults') return faults(request, env);
    if (pathname === '/book') return book(request, env);
    if (request.headers.get('Upgrade') !== 'websocket') return new Response('Needle & Dial counts its listeners here. https://needleanddial.com/\n', { status: 426 });
    if (request.headers.get('Origin') !== SITE) return new Response(null, { status: 403 });
    return env.DIAL.get(env.DIAL.idFromName('dial')).fetch(request);
  },
};

// What's known of a connection goes with it (its attachment), since this sleeps between words and forgets the rest:
// on, the station it's tuned to, if any; since, when it came; told, the number it last heard; from, if its listening goes in
// the book, up to when it's there already.
export class Dial extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.quiet = env.QUIET * 1000; this.room = env.ROOM; this.book = new Book(ctx.storage, env.HOUR * 1000); // in wrangler.jsonc
    ctx.setWebSocketAutoResponse(new WebSocketRequestResponsePair('here', 'yes')); // a radio's word each minute, answered without waking this
  }

  async fetch() {
    if (this.ctx.getWebSockets().length >= this.room) return new Response(null, { status: 503 });
    const { 0: theirs, 1: ours } = new WebSocketPair();
    this.ctx.acceptWebSocket(ours);
    ours.serializeAttachment({ since: Date.now() });
    if (await this.ctx.storage.getAlarm() === null) await this.round();
    return new Response(null, { status: 101, webSocket: theirs });
  }

  webSocketMessage(ws, said) {
    const [is, on = '', how] = (typeof said === 'string' && SAID.exec(said)) || [], now = Date.now();
    if (is === undefined) return;
    const { since } = this.enter(ws, now);
    ws.serializeAttachment({ since, on, ...(how && { from: now }) });
    if (how === ' new') this.book.add(now, on, { came: 1 });
    this.soon();
  }
  webSocketClose(ws, code, reason, clean) { this.enter(ws, clean ? Date.now() : this.heard(ws)); this.soon(); }
  webSocketError(ws) { this.enter(ws, this.heard(ws)); this.soon(); }

  // While anyone's here, now and then and as each hour turns, everybody's time goes in the book and those that have gone quiet
  // are let go.
  async alarm() {
    const all = this.ctx.getWebSockets();
    for (const ws of all) {
      const at = this.enter(ws, this.heard(ws));
      if (!this.here(ws)) { ws.serializeAttachment({ ...at, from: undefined }); ws.close(1001); }
    }
    if (all.length) { this.soon(); await this.round(); }
  }
  round() { const now = Date.now(); return this.ctx.storage.setAlarm(Math.min(now + this.quiet, this.book.end(now))); }
  heard(ws) { // when a word last came from it
    const word = this.ctx.getWebSocketAutoResponseTimestamp(ws);
    return Math.max(ws.deserializeAttachment().since, word ? word.getTime() : 0);
  }
  here(ws) { return ws.readyState === WebSocket.READY_STATE_OPEN && this.heard(ws) > Date.now() - this.quiet; }

  // A radio's time on its station goes in the book: up to now when it says something, and otherwise up to the last word from
  // it, since a phone that has lost its signal says no goodbye.
  enter(ws, to) {
    const at = ws.deserializeAttachment();
    if (at.from < to) { this.book.heard(at.on, at.from, to); at.from = to; ws.serializeAttachment(at); }
    return at;
  }
  // For the book's reader: some hours of it, up to date, and how many of those that go in it are on each station now. It's put
  // in words here, as the Worker has ten milliseconds for an answer on Cloudflare's free plan, and this has thirty seconds.
  read(from, to) {
    for (const ws of this.ctx.getWebSockets()) this.enter(ws, this.heard(ws));
    return JSON.stringify({ now: this.count(), ...this.book.read(from, to) });
  }
  count() {
    const now = Date.now(), n = {};
    for (const ws of this.ctx.getWebSockets()) { const { on, from } = ws.deserializeAttachment(); if (from && this.here(ws)) for (const s of [on, '']) n[s] = (n[s] || 0) + 1; }
    for (const [s, most] of Object.entries(n)) this.book.add(now, s, { most });
    return n;
  }

  // Once a second at most, however many come and go in it, whoever has a new number to hear is told it.
  soon() { this.due ??= setTimeout(() => { this.due = undefined; this.tell(); }, 1000); }
  tell() {
    this.count();
    const stations = {};
    for (const ws of this.ctx.getWebSockets()) { const { on } = ws.deserializeAttachment(); if (on && this.here(ws)) (stations[on] ??= []).push(ws); }
    for (const them of Object.values(stations)) {
      for (const ws of them) {
        const was = ws.deserializeAttachment();
        if (was.told !== them.length) { ws.serializeAttachment({ ...was, told: them.length }); ws.send(`${was.on} ${them.length}`); }
      }
    }
  }
}
