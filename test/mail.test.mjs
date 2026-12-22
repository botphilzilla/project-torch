// The mail endpoint, the unsubscribe link and the shared membership check, with the database and the mail service played by a stub.
import test from "node:test";
import assert from "node:assert/strict";
import { onRequestPost as cron } from "../functions/api/cron/send-alerts.js";
import { onRequest as stop } from "../functions/api/unsubscribe.js";
import { onRequestPost as hook } from "../functions/api/webhooks/stripe.js";
import { onRequestPost as hook0 } from "../functions/api/stripe-webhook.js";
import { onRequestPost as testMail } from "../functions/api/mail-preview.js";
import { need } from "../server/members.js";
import { stopUrl } from "../server/mail.js";
const A = "11111111-1111-1111-1111-111111111111", B = "22222222-2222-2222-2222-222222222222", KEY = "c".repeat(32), SITE = "https://torchcharts.com";
const rec = r => ({ ann: { sm: ["Ann <b>", "", "Gospel", "United States", r, 60, 9, 3, 1, 1], si: [], ts: [], cu: { new: 0 } } });
const row = (k, n, m) => [k, n, "Gospel", "United States", "Rising", 50, m, 0, [], 12];
const FILES = { "/d/asof.json": { asof: "2026-12-25" }, "/d/m2/radar.json": { l: [row("ann", "Ann <b>", 2.5), row("bo", "Bo", 1.2)] }, "/d/m1/radar.json": { l: [row("ann", "Ann <b>", 2.5)] }, "/onthisday.json": { days: { "12-25": { date: "2026-12-25", r: [{ k: "bo", a: "Bo", ti: "Old One", d: "2016-12-25", id: 5, age: 10, pop: 3 }] } } },
  "/d/m2/breakout.json": { l: [["v1", "bo", "Bo - Song (Official Video)", "Bo", "Gospel", "US", 3.1, 140, [], "", 0]] }, "/d/m2/pairs.json": { l: [["Psalms 23", "PSA", 23, 1, 2.2, 3, [["v1", "bo", "Bo - Song", "Bo"]]]] }, "/d/m2/miles.json": { l: [{ t: "Song", a: "Bo", k: "bo", i: "v1", e: 2 }] } };
const env = { CRON_SECRET: KEY, SUPABASE_SECRET_KEY: "sb", MEMBER_COOKIE_SECRET: "m", EMAIL_PROVIDER: "resend", EMAIL_API_KEY: "re", EMAIL_FROM: "TORCH <a@mail.t.co>", MAIL_ADDRESS: "1 Main St, Tulsa, OK", ASSETS: { fetch: async r => { const p = new URL(r.url).pathname, j = p.startsWith("/d/m2/a/") ? rec(40) : FILES[p]; return new Response(JSON.stringify(j || null), { status: j ? 200 : 404 }); } } };
const real = globalThis.fetch; let calls; test.afterEach(() => { globalThis.fetch = real; });
const world = (queue, mail = () => 200, over = {}) => { calls = []; globalThis.fetch = async (u, o = {}) => { u = String(u); const b = o.body ? JSON.parse(o.body) : null, n = u.includes("resend") ? "mail" : u.replace(/.*\/(rpc|auth\/v1)\//, "").split("?")[0]; calls.push([n, b, o]); if (n === "mail") return new Response('{"id":"x"}', { status: mail(b) }); if (n in over) return over[n] === 401 ? new Response("{}", { status: 401 }) : Response.json(over[n]); return n === "mail_queue" ? Response.json(queue) : new Response(null, { status: 204 }); }; };
const run = (b = {}, h = { "x-cron-secret": KEY }, e = env) => cron({ env: e, request: new Request(SITE + "/api/cron/send-alerts", { method: "POST", headers: h, body: JSON.stringify(b) }) });
const of = n => calls.filter(c => c[0] === n).map(c => c[1]);
const RULE = { id: A, target_type: "artist", target_id: "ann", rule_type: "enters_top_50", threshold: 50, last_value: 70, last_sent_at: null };
test("no secret, a wrong one or a short one: nothing runs", async () => {
  world([]); assert.equal((await run({}, {})).status, 401); assert.equal((await run({}, { "x-cron-secret": "nope" })).status, 401); assert.equal((await run({}, { "x-cron-secret": "short" }, { ...env, CRON_SECRET: "short" })).status, 501);
  assert.equal((await run({}, { authorization: "Bearer " + KEY })).status, 200); assert.equal((await run({ kind: "x" })).status, 400); assert.equal(of("mail").length, 0);
});
test("alerts: both kinds of rules in one mail, then both are remembered", async () => {
  world([{ uid: A, email: "a@x.co", tier: 2, data: { rules: [RULE], ws: { data: { lists: [], rules: [{ sc: -1, g: "Gospel", f: "m", v: 2 }] }, seen: {} } } }, { uid: B, email: "b@x.co", tier: 2, data: { rules: [{ ...RULE, id: B, last_value: 40 }], ws: null } }]);
  assert.deepEqual(await (await run()).json(), { sent: 1, quiet: 1, failed: 0, more: false }); const m = of("mail")[0], d = of("mail_done");
  assert.deepEqual(m.to, ["a@x.co"]); assert.equal(calls.find(c => c[0] === "mail")[2].headers["idempotency-key"], `alerts-${A}-2026-12-25`); assert.match(m.html, /now #40, inside the Top 50/); assert.match(m.html, /2\.50×/); assert.ok(!m.html.includes("Ann <b>")); assert.match(m.headers["List-Unsubscribe"], /^<https:\/\/torchcharts\.com\/api\/unsubscribe\?u=1111/);
  assert.equal(d[0].result, "sent"); assert.deepEqual(d[0].vals, { [A]: 40 }); assert.deepEqual(d[0].went, [A]); assert.deepEqual(Object.values(d[0].seen_now.r)[0], ["ann"]); assert.equal(d[1].result, "none");
});
test("the mail service says no: marked failed, rules untouched, the next person still gets theirs", async () => {
  const q = u => ({ uid: u, email: u[0] + "@x.co", tier: 2, data: { rules: [RULE], ws: null } });
  world([q(A), q(B)], b => b.to[0][0] === "1" ? 500 : 200); assert.deepEqual(await (await run()).json(), { sent: 1, quiet: 0, failed: 1, more: false }); assert.deepEqual(of("mail_done").map(d => [d.result, d.vals]), [["failed", undefined], ["sent", { [A]: 40 }]]);
});
test("dry runs and a missing mail service send and mark nothing", async () => {
  const q = [{ uid: A, email: "a@x.co", tier: 2, data: { rules: [RULE], ws: null } }];
  world(q); const j = await (await run({ dry: true })).json(); assert.equal(j.subjects.length, 1); assert.equal(of("mail").length + of("mail_done").length, 0); assert.equal(of("mail_queue")[0].dry, true);
  world(q); assert.equal((await (await run({}, undefined, { ...env, EMAIL_PROVIDER: "" })).json()).sent, 0); assert.equal(calls.length, 0);
});
test("weekly mails: one stamp a week, a postal address, no view counts", async () => {
  world([{ uid: A, email: "a@x.co", tier: 1, data: { follows: ["ann"] } }]); assert.equal((await run({ kind: "briefing" }, undefined, { ...env, MAIL_ADDRESS: "" })).status, 501);
  await run({ kind: "briefing" }); assert.equal(of("mail_queue")[0].st, "w2026-12-21"); let m = of("mail")[0]; assert.match(m.subject, /#40/); assert.match(m.html, /1 Main St/); assert.match(m.html, /Old One/); assert.ok(!/views/i.test(m.html));
  world([{ uid: A, email: "a@x.co", tier: 2, data: {} }]); await run({ kind: "pulse" }); m = of("mail")[0]; assert.match(m.html, /Psalms 23/); assert.match(m.html, /2 days/); assert.ok(!/views/i.test(m.html) && !/Official Video/.test(m.html));
});
test("unsubscribe: opening the link changes nothing, the button does, a changed link never does", async () => {
  world([]); const u = await stopUrl(env, A, "briefing"), go = (l, method) => stop({ env, request: new Request(l, { method }) });
  assert.equal((await go(u, "GET")).status, 200); assert.equal(of("mail_stop").length, 0); assert.equal((await go(u, "POST")).status, 200); assert.deepEqual(of("mail_stop")[0], { who: A, k: "briefing" });
  for (const bad of [u.replace("briefing", "alerts"), u.replace(A, B), u.slice(0, -2)]) assert.equal((await go(bad, "POST")).status, 400); assert.equal(of("mail_stop").length, 1);
});
test("the shared check: 401 signed out, 403 on a lower plan, through on the right one", async () => {
  const r = h => new Request(SITE + "/api/x", { headers: h || {} }), T = { authorization: "Bearer t" };
  world([], undefined, { user: 401 }); assert.equal((await need(env, r(), 2)).status, 401); assert.equal((await need(env, r(T), 2)).status, 401);
  world([], undefined, { user: { id: A, email: "a@x.co" }, member_tier: 1 }); assert.equal((await need(env, r(T), 2)).status, 403); assert.equal((await need(env, r(T), 1)).tier, 1); assert.equal(hook, hook0);
});
test("test mails: preview only, signed in only, and only to the person who asked", async () => {
  const P = "https://v2-preview.torchcharts.pages.dev", go = (o, h) => testMail({ env, request: new Request(o + "/api/mail-preview?kind=pulse&to=x@y.co", { method: "POST", headers: h || {}, body: '{"to":"x@y.co"}' }) }), T = { authorization: "Bearer t" };
  world([], undefined, { user: { id: A, email: "a@x.co", email_confirmed_at: "2026" } }); assert.equal((await go(SITE, T)).status, 404); assert.equal((await go(P)).status, 401); assert.equal(of("mail").length, 0);
  assert.equal((await go(P, T)).status, 200); const c = calls.find(c => c[0] === "mail"); assert.deepEqual(c[1].to, ["a@x.co"]); assert.match(c[1].subject, /^\[Test\]/); assert.match(c[2].headers["idempotency-key"], /^test-pulse-/);
});
test("pictures: public addresses, whole YouTube thumbnails, the logo inside the mail, nothing lost without them", async () => {
  const vid = "abcdefghijk", files = { ...FILES, "/d/av.json": { bo: "dz:9", ann: "yt\"x" }, "/d/m2/breakout.json": { l: [[vid, "bo", "Bo - Song", "Bo", "Gospel", "US", 3.1, 140, [], "", 0]] } }, e = { ...env, ASSETS: { fetch: async r => { const j = files[new URL(r.url).pathname]; return new Response(JSON.stringify(j || null), { status: j ? 200 : 404 }); } } };
  world([{ uid: A, email: "a@x.co", tier: 2, data: {} }]); await run({ kind: "pulse" }, undefined, e); const m = of("mail")[0], src = [...m.html.matchAll(/<img src="([^"]*)"/g)].map(x => x[1]);
  assert.equal(src[0], "cid:torch"); assert.equal(m.attachments[0].content_id, "torch"); assert.ok(m.attachments[0].content.length > 500); assert.ok(src.includes(`https://i.ytimg.com/vi/${vid}/mqdefault.jpg`)); assert.ok(src.some(s => s.includes("&quot;")));
  for (const s of src.slice(1)) assert.match(s, /^https:\/\/(i\.ytimg\.com|yt3\.googleusercontent\.com|e-cdns-images\.dzcdn\.net)\//);
  assert.ok(!/ytimg[^>]*border-radius/.test(m.html)); assert.match(m.text, /Leading Radar\n- Ann <b>: 2\.50×/);
});
