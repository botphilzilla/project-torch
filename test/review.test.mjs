// The reviewers' build: only a fresh signature opens it, nothing can be bought there, and signing in sets up the Team sample account.
import test from "node:test"; import assert from "node:assert/strict";
import { signFor, isReview, reviewer, sample, HEAD, EMAIL } from "../server/review.js";
import { onRequest as lock } from "../preview/_review.js";
import { onRequestPost as login } from "../functions/api/beta-login.js";
const env = { SUPABASE_SECRET_KEY: "k".repeat(40) }, at = "https://review.torchcharts.pages.dev";
const req = (path, sig, o = {}) => new Request(at + path, { ...o, headers: sig ? { [HEAD]: sig } : {} });
const next = async () => new Response("ok", { headers: { "cache-control": "public, max-age=60" } });

test("no signature, an old one, a changed one or another key: closed", async () => {
  const good = await signFor(env), old = await signFor(env, Date.now() - 6 * 60e3), other = await signFor({ SUPABASE_SECRET_KEY: "x" });
  assert.equal(await isReview(env, req("/", good)), true);
  for (const s of ["", old, other, good.slice(0, -1) + (good.endsWith("0") ? "1" : "0"), "1." + good.split(".")[1]]) {
    assert.equal(await isReview(env, req("/", s)), false);
    for (const p of ["/", "/d/m2/radar.json", "/api/beta-login", "/api/team"]) assert.equal((await lock({ request: req(p, s), env, next })).status, 401);
  }
  assert.equal(await isReview({}, req("/", good)), false);
});
test("a signed request opens pages and member files, privately, and nothing is for sale", async () => {
  const s = await signFor(env), r = await lock({ request: req("/d/m2/radar.json", s), env, next });
  assert.equal(r.status, 200); assert.equal(r.headers.get("cache-control"), "max-age=60, private"); assert.equal(r.headers.get("x-torch-review"), "1");
  for (const p of ["/api/checkout", "/api/stripe-webhook", "/api/webhooks/stripe", "/api/cron/send-alerts"]) assert.equal((await lock({ request: req(p, s, { method: "POST" }), env, next })).status, 404);
});
test("signing in makes the Team account without a founding number or a Stripe id", async t => {
  const calls = [], f0 = globalThis.fetch; t.after(() => { globalThis.fetch = f0 });
  globalThis.fetch = async (u, o) => { calls.push([String(u), o && o.body && JSON.parse(o.body), o && o.headers]); return new Response(String(u).includes("generate_link") ? JSON.stringify({ id: "u1", hashed_token: "tok" }) : "", { status: String(u).includes("team_seats") ? 409 : 200 }) };
  const no = await login({ request: req("/api/beta-login", "", { method: "POST" }), env }); assert.equal(no.status, 501); assert.equal(calls.length, 0);
  const r = await login({ request: req("/api/beta-login", await signFor(env), { method: "POST" }), env });
  assert.deepEqual(await r.json(), { email: EMAIL, token_hash: "tok" });
  const m = calls.find(c => c[0].includes("/memberships?")); assert.equal(m[1].tier, 3); assert.equal(m[1].status, "trialing"); assert.ok(!("subscription_id" in m[1]));
  const rest = calls.filter(c => c[0].includes("/rest/v1/") && !c[0].includes("/memberships?")); assert.equal(rest.length, sample("u1").length);
  for (const c of rest) assert.match(c[2].prefer, /ignore-duplicates/); // what a reviewer changed stays
});
