// POST { plan: "pro_m" } with the signed-in person's token -> { url } of a Stripe Checkout page.
// Someone who already has a membership gets the billing page instead, so nobody is charged twice.
// Pro starts with 7 free days, card first (Philip's pick), once per person: a memberships row, even an ended one, means no trial.
// Stripe handles sales tax and disputes (Managed Payments, Philip's pick). STRIPE_MANAGED = 0 turns that off.
import { json, user, db, hmac } from "../../server/members.js";
import { stripe, priceOf, PLANS, alive, stopped } from "../../server/stripe.js";
const TRIAL = 7; // days; site/v2/shell.js says the same number to visitors
const LIVE = "https://torchcharts.com/", TEST = "https://v2-preview.torchcharts.pages.dev/";
export async function onRequestPost({ request, env }) {
  const HOME = request.url.startsWith(TEST) ? TEST : LIVE, plan = String((await request.json().catch(() => ({}))).plan || "");
  if (plan !== "manage" && !Object.hasOwn(PLANS, plan)) return json({ error: "unknown plan" }, 400);
  if (!env.STRIPE_SECRET_KEY || !env.SUPABASE_SECRET_KEY || (plan !== "manage" && !priceOf(env, plan))) return json({ error: "not set up" }, 501);
  try {
    const u = await user(env, request); if (!u) return json({ error: "sign in" }, 401);
    const row = (await db(env, `memberships?user_id=eq.${u.id}&select=status,customer_id`))[0];
    if (row && row.customer_id && (plan === "manage" || alive(row.status) || stopped(row.status))) return json({ url: (await stripe(env, "billing_portal/sessions", { customer: row.customer_id, return_url: HOME + "?member=2#pro" })).url });
    if (plan === "manage") return json({ error: "no membership" }, 404);
    const form = { mode: "subscription", integration_identifier: "torch_membership_kqzvhwme", "line_items[0][price]": priceOf(env, plan), "line_items[0][quantity]": "1", client_reference_id: u.id, "metadata[uid]": u.id, "subscription_data[metadata][uid]": u.id, ...(row && row.customer_id ? { customer: row.customer_id } : u.email ? { customer_email: u.email } : {}), ...(!row && PLANS[plan] === 2 ? { "subscription_data[trial_period_days]": String(TRIAL), payment_method_collection: "always" } : {}), allow_promotion_codes: "true", ...(env.STRIPE_MANAGED === "0" ? {} : { "managed_payments[enabled]": "true" }), success_url: HOME + "?member=1#perks", cancel_url: HOME + "#pro" };
    // A double tap within ten minutes gets the same checkout page back, not a second one that could also be paid.
    const s = await stripe(env, "checkout/sessions", form, "torch-" + await hmac(u.id, Math.floor(Date.now() / 6e5) + JSON.stringify(form)));
    return json({ url: s.url });
  } catch (e) { console.log(e.message); return json({ error: "try again" }, 502); }
}
