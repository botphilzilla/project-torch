// Stripe over plain HTTPS, no package. Plans map to price ids kept in Cloudflare (STRIPE_PRICE_FAN_M and so on).
import { hmac, same } from "./members.js";
const VERSION = "2025-03-31.basil"; // the oldest version that knows managed_payments
export const PLANS = { fan_m: 1, fan_y: 1, pro_m: 2, pro_y: 2, team_m: 3, team_y: 3 };
export const priceOf = (env, plan) => PLANS[plan] ? env["STRIPE_PRICE_" + plan.toUpperCase()] || "" : "";
export const planOf = (env, price) => Object.keys(PLANS).find(p => price && priceOf(env, p) === price) || "";
export async function stripe(env, path, form) {
  const r = await fetch("https://api.stripe.com/v1/" + path, { method: form ? "POST" : "GET", headers: { authorization: "Bearer " + env.STRIPE_SECRET_KEY, "stripe-version": VERSION, ...(form ? { "content-type": "application/x-www-form-urlencoded" } : {}) }, body: form ? new URLSearchParams(form).toString() : undefined });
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
// A subscription as a memberships row. Newer Stripe versions keep the period end on the item.
export function toRow(env, sub) {
  const it = ((sub.items || {}).data || [])[0] || {}, plan = planOf(env, (it.price || {}).id), end = sub.current_period_end || it.current_period_end;
  return { user_id: (sub.metadata || {}).uid || null, tier: PLANS[plan] || 0, plan, status: sub.status, customer_id: typeof sub.customer === "string" ? sub.customer : (sub.customer || {}).id, subscription_id: sub.id, current_period_end: end ? new Date(end * 1000).toISOString() : null, cancel_at_period_end: !!sub.cancel_at_period_end, updated_at: new Date().toISOString() };
}
export const alive = s => ["active", "trialing", "past_due"].includes(s);
