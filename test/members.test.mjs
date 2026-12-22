// node --test test/  : the gate, the pass, Stripe's signature and webhook, alerts and mail. No network: fetch is faked.
import test from "node:test"; import assert from "node:assert/strict";
import { makePass, readPass, hmac, isMember } from "../server/members.js";
import { verify, toRow, priceOf, planOf } from "../server/stripe.js";
import { digest, alertMail } from "../server/alerts.js";
import { layout } from "../server/mail.js";
import { send } from "../server/email.js";
import { onRequestPost as hook } from "../functions/api/stripe-webhook.js";
import { onRequestPost as checkout } from "../functions/api/checkout.js";
import { onRequestPost as entitle } from "../functions/api/entitle.js";
import { onRequest as gate } from "../functions/_middleware.js";
const m2 = gate, m1 = c => gate({ ...c, request: new Request(c.request.url.replace("/m2/", "/m1/"), c.request) });
const S = "test-secret", req = (c, u = "https://torchcharts.com/d/m2/radar.json") => new Request(u, { headers: c ? { cookie: "torch_m=" + c } : {} });
const next = async () => new Response("{}", { headers: { "cache-control": "public, max-age=9" } });
const E = { SUPABASE_SECRET_KEY: "k", MEMBER_COOKIE_SECRET: S, STRIPE_SECRET_KEY: "sk", STRIPE_WEBHOOK_SECRET: "wh", STRIPE_PRICE_PRO_M: "price_pm", STRIPE_PRICE_TEAM_Y: "price_ty" };
const real = globalThis.fetch, fake = f => { const log = []; globalThis.fetch = async (u, o = {}) => { log.push([String(u), o]); const r = f(String(u), o); return new Response(JSON.stringify(r === undefined ? null : r), { status: r && r.__s || 200 }); }; return log; };
test.afterEach(() => { globalThis.fetch = real; });
test("files are closed by default, and with a missing secret", async () => {
  for (const f of [m1, m2]) { assert.equal((await f({ request: req(), env: E, next, data: {} })).status, 401); assert.equal((await f({ request: req("3.9999999999.u.x"), env: {}, next, data: {} })).status, 401); }
});
test("each tier opens its own files and not the next one's", async () => {
  const p1 = await makePass(S, 1, "u"), p2 = await makePass(S, 2, "u");
  assert.equal((await m1({ request: req(p1), env: E, next, data: {} })).status, 200);
  assert.equal((await m2({ request: req(p1), env: E, next, data: {} })).status, 403);
  const r = await m2({ request: req(p2), env: E, next, data: {} }); assert.equal(r.status, 200); assert.match(r.headers.get("cache-control"), /^private/);
});
test("other spellings of a member file's address are refused", async () => {
  for (const u of ["/d/m2%2Fradar.json", "/d%2Fm2/radar.json", "/d//m2/radar.json", "/d/%6d2/radar.json", "/d/m2%252Fradar.json", "/d/m1/..%2Fm2/radar.json", "//d/m2/radar.json", "/d%5Cm2/radar.json"]) assert.ok(isMember(u), u);
  for (const u of ["/d/core.json", "/d/a/7f.json", "/artist/m2", "/d/c/day-w-all.json", "/magazine/x"]) assert.ok(!isMember(u), u);
  const p = await makePass(S, 3, "u"); for (const u of ["/d/m2%2Fradar.json", "/d//m2/radar.json", "/d/m2//radar.json", "/d/m1/..%2Fm2/radar.json"]) assert.equal((await gate({ request: req(p, "https://torchcharts.com" + u), env: E, next })).status, 404, u);
});
test("a changed, foreign or expired pass is refused", async () => {
  const p = await makePass(S, 1, "u"); assert.equal(await readPass(S, req(p.replace(/^1/, "3"))), 0); assert.equal(await readPass("other", req(p)), 0);
  assert.equal(await readPass(S, req(await makePass(S, 3, "u", Date.now() - 13 * 36e5))), 0); assert.equal(await readPass(S, req("nonsense")), 0);
});
test("everything else passes straight through", async () => { assert.equal((await gate({ request: req(null, "https://torchcharts.com/d/core.json"), env: {}, next })).headers.get("cache-control"), "public, max-age=9"); });
test("entitle: tier in, signed pass out; not signed in = 401", async () => {
  fake(u => u.includes("/auth/v1/user") ? { id: "u1", email: "A@b.co", email_confirmed_at: "x" } : 2);
  const r = await entitle({ env: E, request: new Request("https://torchcharts.com/api/entitle", { method: "POST", headers: { authorization: "Bearer t" } }) });
  assert.equal((await r.json()).tier, 2); const c = r.headers.get("set-cookie"); assert.match(c, /HttpOnly; Secure/); assert.equal(await readPass(S, req(c.match(/torch_m=([^;]+)/)[1])), 2);
  assert.equal((await entitle({ env: E, request: new Request("https://torchcharts.com/api/entitle", { method: "POST" }) })).status, 401);
});
const sub = (o = {}) => ({ id: "sub_1", status: "active", customer: "cus_1", metadata: { uid: "u1" }, items: { data: [{ price: { id: "price_pm" }, current_period_end: 2e9 }] }, ...o });
const call = async (ev, sig) => { const raw = JSON.stringify(ev), t = Math.floor(Date.now() / 1000); return hook({ env: E, request: new Request("https://torchcharts.com/api/stripe-webhook", { method: "POST", body: raw, headers: { "stripe-signature": sig || `t=${t},v1=${await hmac("wh", t + "." + raw)}` } }) }); };
test("stripe signature: good, forged, old", async () => {
  const t = Math.floor(Date.now() / 1000); assert.ok(await verify("wh", `t=${t},v1=${await hmac("wh", t + ".{}")}`, "{}"));
  assert.equal(await verify("wh", `t=${t},v1=${"0".repeat(64)}`, "{}"), null); assert.equal(await verify("wh", `t=${t - 999},v1=${await hmac("wh", (t - 999) + ".{}")}`, "{}"), null);
  assert.equal((await call({ type: "customer.subscription.updated", data: { object: { id: "sub_1" } } }, "t=1,v1=00")).status, 400);
});
test("webhook saves the plan it reads back from Stripe", async () => {
  const log = fake((u, o) => u.includes("stripe.com") ? sub() : o.method === "POST" ? undefined : []);
  assert.equal((await call({ type: "customer.subscription.created", data: { object: { id: "sub_1", status: "incomplete" } } })).status, 200);
  const row = JSON.parse(log.find(l => l[1].method === "POST")[1].body); assert.equal(row.tier, 2); assert.equal(row.plan, "pro_m"); assert.equal(row.user_id, "u1"); assert.equal(row.current_period_end, "2033-05-18T03:33:20.000Z");
});
test("a cancel from the billing page is saved, and access stays until the paid time ends", () => {
  const on = toRow(E, sub()), off = toRow(E, sub({ cancel_at: 2e9, cancel_at_period_end: false })), old = toRow(E, sub({ cancel_at_period_end: true }));
  assert.equal(on.cancel_at_period_end, false); assert.equal(off.cancel_at_period_end, true); assert.equal(old.cancel_at_period_end, true);
  assert.equal(off.tier, 2); assert.equal(off.status, "active");
});
test("an old subscription ending never cancels the new one", async () => {
  const log = fake((u, o) => u.includes("stripe.com") ? sub({ id: "sub_old", status: "canceled" }) : [{ subscription_id: "sub_new", status: "active" }]);
  assert.match((await (await call({ type: "customer.subscription.deleted", data: { object: { id: "sub_old" } } })).json()).skipped, /older/); assert.ok(!log.some(l => l[1].method === "POST"));
});
test("an unknown price asks Stripe to retry instead of saving a wrong plan", async () => { fake(u => u.includes("stripe.com") ? sub({ items: { data: [{ price: { id: "price_x" } }] } }) : []); assert.equal((await call({ type: "customer.subscription.updated", data: { object: { id: "sub_1" } } })).status, 500); assert.equal(toRow(E, sub({ items: { data: [] } })).tier, 0); });
const buy = plan => checkout({ env: E, request: new Request("https://torchcharts.com/api/checkout", { method: "POST", headers: { authorization: "Bearer t" }, body: JSON.stringify({ plan }) }) });
test("checkout: right price for the right person; members go to billing; no setup = 501", async () => {
  let log = fake(u => u.includes("/auth/") ? { id: "u1", email: "a@b.co", email_confirmed_at: "x" } : u.includes("stripe.com") ? { url: "https://checkout.stripe.com/x" } : []);
  assert.equal((await (await buy("pro_m")).json()).url, "https://checkout.stripe.com/x"); const f = new URLSearchParams(log.find(l => l[0].includes("stripe.com"))[1].body); assert.equal(f.get("line_items[0][price]"), "price_pm"); assert.equal(f.get("subscription_data[metadata][uid]"), "u1");
  log = fake(u => u.includes("/auth/") ? { id: "u1", email: "" } : u.includes("stripe.com") ? { url: "https://billing.stripe.com/x" } : [{ status: "active", customer_id: "cus_1" }]);
  await buy("pro_m"); assert.ok(log.some(l => l[0].endsWith("billing_portal/sessions")));
  assert.equal((await buy("fan_m")).status, 501); assert.equal((await buy("__proto__")).status, 400);
});
const rows = [["a", "Ann", "Latin", "", "", 90, 2.1, 0, [], 40], ["b", "Bo <b>", "Rap", "", "", 50, 1.2, 0, [], 0]], ws = { lists: [{ n: "Tour", l: [{ k: "b" }] }], rules: [{ sc: -1, g: "All", f: "m", v: 1.1 }, { sc: 0, g: "All", f: "dr", v: 100 }] };
test("alerts mail new matches once, and names are escaped", () => { const d = digest(ws, rows); assert.equal(d.hits.length, 1); assert.equal(d.hits[0].rows.length, 2); assert.equal(digest(ws, rows, d.seen).hits.length, 0); const m = layout("alerts", alertMail(d.hits), "2026-12-21", "https://torchcharts.com/api/unsubscribe?u=1", ""); assert.match(m.subject, /2 artists/); assert.match(m.headers["List-Unsubscribe-Post"], /One-Click/); assert.ok(m.html.includes("Bo &lt;b&gt;") && !m.html.includes("Bo <b>")); });
test("mail: each provider gets its own shape; log sends nothing; bad settings stop", async () => {
  const log = fake(() => ({ id: "m1" })), m = { to: "a@b.co", subject: "Hi\nBcc: x", html: "x", text: "x", tags: ["k"] }, k = { EMAIL_API_KEY: "k", EMAIL_FROM: "TORCH <a@t.co>" };
  await send({}, m); assert.equal(log.length, 0); await send({ ...k, EMAIL_PROVIDER: "resend" }, m); await send({ ...k, EMAIL_PROVIDER: "brevo" }, m); assert.equal(JSON.parse(log[0][1].body).subject, "Hi Bcc: x"); assert.equal(JSON.parse(log[1][1].body).sender.email, "a@t.co");
  await assert.rejects(send({ EMAIL_PROVIDER: "resend" }, m)); await assert.rejects(send({}, { ...m, to: "a@b.co, c@d.co" }));
});
test("Managed Payments: on unless STRIPE_MANAGED is 0", async () => {
  for (const [v, want] of [["", "true"], ["0", null]]) {
    const log = fake(u => u.includes("/auth/") ? { id: "u1", email: "a@b.co", email_confirmed_at: "x" } : u.includes("stripe.com") ? { url: "https://checkout.stripe.com/x" } : []);
    await checkout({ env: { ...E, STRIPE_MANAGED: v }, request: new Request("https://torchcharts.com/api/checkout", { method: "POST", headers: { authorization: "Bearer t" }, body: JSON.stringify({ plan: "pro_m" }) }) });
    const c = log.find(l => l[0].includes("stripe.com"))[1];
    assert.equal(new URLSearchParams(c.body).get("managed_payments[enabled]"), want); assert.match(c.headers["stripe-version"], /^2026-/);
  }
});
const PERIOD = "2033-05-18T03:33:20.000Z", paid = old => fake((u, o) => u.includes("invoice_payments") ? { data: [{ invoice: "in_1" }] } : u.includes("/invoices/") ? { parent: { subscription_details: { subscription: "sub_1" } } } : u.includes("/charges/") ? { payment_intent: "pi_1" } : u.includes("stripe.com") ? sub() : o.method === "POST" ? undefined : old ? [old] : []);
const saved = log => { const l = log.find(l => l[1].method === "POST" && l[0].includes("memberships")); return l && JSON.parse(l[1].body).status; };
test("a full refund or a dispute stops access; a part refund does not", async () => {
  const mine = { subscription_id: "sub_1", status: "active", current_period_end: PERIOD };
  let log = paid(mine); await call({ type: "charge.refunded", data: { object: { id: "ch_1", refunded: true, payment_intent: "pi_1" } } }); assert.equal(saved(log), "refunded");
  log = paid(mine); await call({ type: "charge.dispute.created", data: { object: { id: "dp_1", charge: "ch_1", payment_intent: null } } }); assert.equal(saved(log), "disputed");
  log = paid(mine); await call({ type: "charge.refunded", data: { object: { id: "ch_1", refunded: false, payment_intent: "pi_1" } } }); assert.equal(log.length, 0);
  log = paid({ ...mine, subscription_id: "sub_new" }); await call({ type: "charge.refunded", data: { object: { id: "ch_1", refunded: true, payment_intent: "pi_1" } } }); assert.equal(saved(log), undefined);
});
test("a refunded period stays closed on later messages and opens again when the next one is paid", async () => {
  let log = paid({ subscription_id: "sub_1", status: "refunded", current_period_end: PERIOD.replace(".000Z", "+00:00") }); await call({ type: "customer.subscription.updated", data: { object: { id: "sub_1" } } }); assert.equal(saved(log), "refunded");
  log = paid({ subscription_id: "sub_1", status: "refunded", current_period_end: "2033-04-18T03:33:20+00:00" }); await call({ type: "invoice.paid", data: { object: { id: "in_2", parent: { subscription_details: { subscription: "sub_1" } } } } }); assert.equal(saved(log), "active");
});
test("someone refunded but still subscribed is sent to billing, never charged twice", async () => {
  const log = fake(u => u.includes("/auth/") ? { id: "u1", email: "" } : u.includes("stripe.com") ? { url: "https://billing.stripe.com/x" } : [{ status: "refunded", customer_id: "cus_1" }]);
  await buy("pro_m"); assert.ok(log.some(l => l[0].endsWith("billing_portal/sessions"))); assert.ok(!log.some(l => l[0].endsWith("checkout/sessions")));
});
test("sandbox prices are used only with a test key, and settings win over them", () => {
  const t = { STRIPE_SECRET_KEY: "sk_test_x" }; for (const p of ["fan_m", "fan_y", "pro_m", "pro_y", "team_m", "team_y"]) assert.equal(planOf(t, priceOf(t, p)), p);
  assert.equal(priceOf({ STRIPE_SECRET_KEY: "sk_live_x" }, "pro_m"), ""); assert.equal(priceOf({ ...t, STRIPE_PRICE_PRO_M: "price_own" }, "pro_m"), "price_own");
});
test("7 free days: Pro only, card first, and only for a first membership", async () => {
  const days = async (plan, rows) => { const log = fake(u => u.includes("/auth/") ? { id: "u1", email: "a@b.co", email_confirmed_at: "x" } : u.includes("stripe.com") ? { url: "https://checkout.stripe.com/x" } : rows); await buy(plan); const f = new URLSearchParams(log.find(l => l[0].endsWith("checkout/sessions"))[1].body); return [f.get("subscription_data[trial_period_days]"), f.get("payment_method_collection")]; };
  assert.deepEqual(await days("pro_m", []), ["7", "always"]); assert.deepEqual(await days("team_y", []), [null, null]);
  assert.deepEqual(await days("pro_m", [{ status: "canceled", customer_id: "cus_1" }]), [null, null]);
  assert.equal(toRow(E, sub({ status: "trialing" })).tier, 2);
});
test("a double tap on a plan reuses one checkout; another plan gets its own", async () => {
  const now = Date.now; Date.now = () => 18e11; try {
    const log = fake(u => u.includes("/auth/") ? { id: "u1", email: "a@b.co", email_confirmed_at: "x" } : u.includes("stripe.com") ? { url: "https://checkout.stripe.com/x" } : []);
    await buy("pro_m"); await buy("pro_m"); await buy("team_y"); const k = log.filter(l => l[0].endsWith("checkout/sessions")).map(l => l[1].headers["idempotency-key"]);
    assert.ok(k[0]); assert.equal(k[0], k[1]); assert.notEqual(k[0], k[2]);
  } finally { Date.now = now; }
});
test("a Stripe test payment gives its founding number back, a real one keeps it", async () => {
  for (const [key, n] of [["sk_test_x", 1], ["sk_live_x", 0]]) {
    const log = fake((u, o) => u.includes("stripe.com") ? sub() : o.method ? undefined : []), was = E.STRIPE_SECRET_KEY; E.STRIPE_SECRET_KEY = key;
    try { assert.equal((await call({ type: "customer.subscription.created", data: { object: { id: "sub_1" } } })).status, 200); } finally { E.STRIPE_SECRET_KEY = was; }
    const del = log.filter(l => l[1].method === "DELETE"); assert.equal(del.length, n); if (n) assert.match(del[0][0], /member_badges\?user_id=eq\.u1&created_at=gt\./);
  }
});
test("a late Stripe message about a deleted account is accepted and dropped", async () => {
  fake((u, o) => u.includes("stripe.com") ? sub() : []); const f = globalThis.fetch; globalThis.fetch = async (u, o = {}) => o.method === "POST" && /memberships/.test(u) ? new Response('{"code":"23503"}', { status: 409 }) : f(u, o);
  const r = await call({ type: "customer.subscription.deleted", data: { object: { id: "sub_1" } } }); assert.equal(r.status, 200); assert.match((await r.json()).skipped, /deleted/);
});
