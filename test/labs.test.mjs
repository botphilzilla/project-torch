// node --test test/labs.test.mjs : what each kind of visitor may see of TORCH Labs, and who may move a feature along. No network.
import test from "node:test"; import assert from "node:assert/strict";
import { onRequestGet as flags } from "../functions/api/labs/flags.js";
import { onRequest as admin } from "../functions/api/labs/admin.js";
import { flagOn } from "../server/labs.js";
const E = { SUPABASE_SECRET_KEY: "k" }, F = [["exp", "experimental", "torchbearer"], ["prob", "beta", "pro"], ["out", "graduated", "pro"], ["old", "retired", "torchbearer"]], real = globalThis.fetch; let log = [], who = null, tier = 0, isAdm = false;
globalThis.fetch = async (u, o = {}) => { u = String(u); const k = u.replace(/^.*\/(rest|auth)\/v1\//, "").split("?")[0], b = o.body && JSON.parse(o.body); log.push([k, o.method || "GET", b]);
  if (k === "user") return who ? Response.json({ id: who, email: "A@x.co", email_confirmed_at: "2026" }) : new Response("{}", { status: 401 });
  if (k === "rpc/labs_eval") { const t = b.uid ? tier : 0; return Response.json(F.map(([id, status, min_tier]) => { const ok = status === "graduated" || (status !== "retired" && t >= { torchbearer: 1, pro: 2, team: 3 }[min_tier]); return { id, name: id, description: "d", status, min_tier, unlocked: ok, enabled: ok }; })); }
  if (k === "site_admins") return Response.json(isAdm ? [{ user_id: who }] : []); if (k === "rpc/labs_summary") return Response.json([{ id: "exp" }]); if (k === "feature_flags") return Response.json([{ id: "exp" }]); return Response.json(null); };
test.after(() => { globalThis.fetch = real; });
const as = (w, t = 0, a = false) => { who = w; tier = t; isAdm = a; log = []; }, H = () => who ? { authorization: "Bearer tok" } : {};
const get = async (h = {}) => { const r = await flags({ env: E, request: new Request("https://torchcharts.com/api/labs/flags", { headers: { ...H(), ...h } }) }); return [r, await r.json()]; };
const post = b => admin({ env: E, request: new Request("https://torchcharts.com/api/labs/admin", { method: "POST", headers: H(), body: JSON.stringify(b) }) });

test("a visitor gets only what graduated, and no names of unreleased work", async () => { as(null); const [r, j] = await get(); assert.deepEqual(j.flags, { exp: false, prob: false, out: true, old: false }); assert.deepEqual(j.list, []); assert.ok(!("signed" in j)); assert.match(r.headers.get("cache-control"), /max-age=60/); assert.equal(log.find(x => x[0] === "rpc/labs_eval")[2].uid, null); });
test("a free or canceled account gets false whatever its page claims", async () => { as("u1", 0); const [r, j] = await get({ cookie: "torch-tier=3", "x-tier": "3" }); assert.deepEqual(j.flags, { exp: false, prob: false, out: true, old: false }); assert.deepEqual(j.list, []); assert.equal(r.headers.get("cache-control"), "no-store"); });
test("a Torchbearer sees the Pro one locked, and retired ones not at all", async () => { as("u1", 1); const [, j] = await get(); assert.equal(j.flags.exp, true); assert.equal(j.flags.prob, false); assert.deepEqual(j.list.map(x => [x.id, x.unlocked]), [["exp", true], ["prob", false]]); assert.deepEqual(j.gone, ["old"]); });
test("flagOn guards a Function, and says no when the database is away", async () => { as("u1", 2); const q = new Request("https://torchcharts.com/x", { headers: H() }); assert.equal(await flagOn(E, q, "prob"), true); assert.equal(await flagOn(E, q, "nope"), false); assert.equal(await flagOn({}, q, "nope"), false); });
test("without the server key nothing is on", async () => { const r = await flags({ env: {}, request: new Request("https://torchcharts.com/api/labs/flags") }); assert.deepEqual((await r.json()).flags, {}); });
test("only an admin moves a feature, and only to a real status", async () => {
  as(null); assert.equal((await post({ id: "exp", status: "beta" })).status, 401); as("u1", 3); assert.equal((await post({ id: "exp", status: "graduated" })).status, 404); assert.ok(!log.some(x => x[1] === "PATCH"));
  as("u1", 0, true); assert.equal((await post({ id: "exp", status: "live" })).status, 400); assert.equal((await post({ id: "exp&x=1", status: "beta" })).status, 400); assert.ok(!log.some(x => x[1] === "PATCH")); assert.equal((await post({ id: "exp", status: "graduated" })).status, 200); assert.deepEqual(log.find(x => x[1] === "PATCH")[2], { status: "graduated" });
});
