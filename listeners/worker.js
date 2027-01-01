// SPDX-License-Identifier: MPL-2.0
// How many are listening to each station right now (docs/listeners.md): a small program that runs at Cloudflare, as a Worker
// and one Durable Object. A radio that's on holds a connection to it and says which station it's tuned to, and is told how
// many are there, itself among them, each time that changes (src/page/10-company.js). That's all it's told and all it
// knows, and it writes nothing down: a connection that ends takes what it said with it. The radio's error reports come to
// the same program, and are a matter of their own (faults.js).
import { DurableObject } from 'cloudflare:workers';
import { Faults, faults } from './faults.js';
export { Faults };

const SITE = 'https://needleanddial.com'; // url, in src/site.json
const STATION = /^[a-z0-9]{1,16}$/; // a station's key, in src/stations.json

export default {
  async fetch(request, env) {
    if (new URL(request.url).pathname === '/faults') return faults(request, env);
    if (request.headers.get('Upgrade') !== 'websocket') return new Response('Needle & Dial counts its listeners here. https://needleanddial.com/\n', { status: 426 });
    if (request.headers.get('Origin') !== SITE) return new Response(null, { status: 403 });
    return env.DIAL.get(env.DIAL.idFromName('dial')).fetch(request);
  },
};

// What's known of a connection goes with it (its attachment), since this sleeps between words and forgets the rest:
// on, the station it's tuned to, if any; since, when it came; told, the number it last heard.
export class Dial extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.quiet = env.QUIET * 1000; this.room = env.ROOM; // in wrangler.jsonc
    ctx.setWebSocketAutoResponse(new WebSocketRequestResponsePair('here', 'yes')); // a radio's word each minute, answered without waking this
  }

  async fetch() {
    if (this.ctx.getWebSockets().length >= this.room) return new Response(null, { status: 503 });
    const { 0: theirs, 1: ours } = new WebSocketPair();
    this.ctx.acceptWebSocket(ours);
    ours.serializeAttachment({ since: Date.now() });
    if (await this.ctx.storage.getAlarm() === null) await this.ctx.storage.setAlarm(Date.now() + this.quiet);
    return new Response(null, { status: 101, webSocket: theirs });
  }

  webSocketMessage(ws, said) {
    if (typeof said !== 'string' || (said && !STATION.test(said))) return;
    ws.serializeAttachment({ since: ws.deserializeAttachment().since, on: said });
    this.soon();
  }
  webSocketClose() { this.soon(); }
  webSocketError() { this.soon(); }

  // Those that have gone quiet are let go, now and then while anyone's here.
  async alarm() {
    const all = this.ctx.getWebSockets();
    for (const ws of all) if (!this.here(ws)) ws.close(1001);
    if (all.length) { this.soon(); await this.ctx.storage.setAlarm(Date.now() + this.quiet); }
  }
  here(ws) {
    const word = this.ctx.getWebSocketAutoResponseTimestamp(ws);
    return ws.readyState === WebSocket.READY_STATE_OPEN && Math.max(ws.deserializeAttachment().since, word ? word.getTime() : 0) > Date.now() - this.quiet;
  }

  // Once a second at most, however many come and go in it, whoever has a new number to hear is told it.
  soon() { this.due ??= setTimeout(() => { this.due = undefined; this.tell(); }, 1000); }
  tell() {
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
