// Stripe over plain HTTPS, no package. Plans map to price ids kept in Cloudflare (STRIPE_PRICE_FAN_M and so on).
import { hmac, same } from "./members.js";
const VERSION = "2026-12-16.endive"; // sent with every call, so a change in the Stripe account can't change what comes back
export const PLANS = { fan_m: 1, fan_y: 1, pro_m: 2, pro_y: 2, team_m: 3, team_y: 3 };
// The sandbox's own prices, used only with a test key, so the preview needs no price settings. Price ids are not secret.
const TEST_PRICES = { fan_m: "price_1UpP7m11cXz2oDJFrDdISnsA", fan_y: "price_1UpP7n11cXz2oDJFKXDHNNXh", pro_m: "price_1UpP7n11cXz2oDJFmBJiBe99", pro_y: "price_1UpP7o11cXz2oDJF15lRNYlD", team_m: "price_1UpP7p11cXz2oDJFgNZG7Unw", team_y: "price_1UpP7p11cXz2oDJFl2Ac4bNF" };
export const testKey = env => /^(sk|rk)_test_/.test(env.STRIPE_SECRET_KEY || "");
export const priceOf = (env, plan) => PLANS[plan] ? env["STRIPE_PRICE_" + plan.toUpperCase()] || (testKey(env) ? TEST_PRICES[plan] : "") : "";
export const planOf = (env, price) => Object.keys(PLANS).find(p => price && priceOf(env, p) === price) || "";
export async function stripe(env, path, form, once) {
  const r = await fetch("https://api.stripe.com/v1/" + path, { method: form ? "POST" : "GET", headers: { authorization: "Bearer " + env.STRIPE_SECRET_KEY, "stripe-version": VERSION, ...(once ? { "idempotency-key": once } : {}), ...(form ? { "content-type": "application/x-www-form-urlencoded" } : {}) }, body: form ? new URLSearchParams(form).toString() : undefined });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error("stripe " + r.status + " " + ((j.error || {}).code || ""));
  return j;
}
// Stripe-Signature: t=<seconds>,v1=<hex>[,v1=<hex>]. Signed text is "<t>.<raw body>". Older than 5 minutes is refused.
export async function verify(secret, header, raw, now = Date.now()) {
  const p = String(header || "").split(",").map(x => x.split("=")), t = (p.find(x => x[0] === "t") || [])[1], v = p.filter(x => x[0] === "v1").map(x => x[1] || "");
  if (!secret || !t || !v.length || Math.abs(now / 1000 - +t) > 300) return null;
  const want = await hmac(secret, t + "." + raw);
  return v.some(x => same(x, want)) ? JSON.parse(raw) : null;
}
// A subscription as a memberships row. Newer Stripe versions keep the period end on the item, and a cancel
// from the billing page arrives as a cancel_at date with cancel_at_period_end still false.
export function toRow(env, sub) {
  const it = ((sub.items || {}).data || [])[0] || {}, plan = planOf(env, (it.price || {}).id), end = sub.current_period_end || it.current_period_end;
  return { user_id: (sub.metadata || {}).uid || null, tier: PLANS[plan] || 0, plan, status: sub.status, customer_id: typeof sub.customer === "string" ? sub.customer : (sub.customer || {}).id, subscription_id: sub.id, current_period_end: end ? new Date(end * 1000).toISOString() : null, cancel_at_period_end: !!(sub.cancel_at_period_end || sub.cancel_at), updated_at: new Date().toISOString() };
}
// Which subscription a payment belongs to: payment -> invoice -> subscription. Null for a payment that is not a membership.
export async function subOfPayment(env, o) {
  const pi = o.payment_intent || (o.charge ? (await stripe(env, "charges/" + encodeURIComponent(o.charge))).payment_intent : null); if (!pi) return null;
  const l = await stripe(env, "invoice_payments?" + new URLSearchParams({ "payment[type]": "payment_intent", "payment[payment_intent]": pi, status: "paid", limit: "1" }));
  const inv = ((l.data || [])[0] || {}).invoice; if (!inv) return null;
  return subOfInvoice(await stripe(env, "invoices/" + encodeURIComponent(inv)));
}
export const subOfInvoice = i => ((i.parent || {}).subscription_details || {}).subscription || null;
// Access stops for the period that was refunded or disputed. The subscription itself is left as it is in Stripe.
export const stopped = s => ["refunded", "disputed"].includes(s);
export const alive = s => ["active", "trialing", "past_due"].includes(s);
