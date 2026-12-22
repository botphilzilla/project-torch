// Stripe calls this when a membership starts, renews, changes or ends. The signature is checked first, then the subscription is
// read back from Stripe, so late, repeated or out-of-order calls all land on the same row.
// Events to switch on in Stripe: checkout.session.completed, customer.subscription.created / updated / deleted.
import { json, db } from "../../server/members.js";
import { stripe, verify, toRow, alive } from "../../server/stripe.js";
export async function onRequestPost({ request, env }) {
  if (!env.STRIPE_WEBHOOK_SECRET || !env.STRIPE_SECRET_KEY || !env.SUPABASE_SECRET_KEY) return json({ error: "not set up" }, 501);
  const raw = await request.text(), ev = await verify(env.STRIPE_WEBHOOK_SECRET, request.headers.get("stripe-signature"), raw).catch(() => null);
  if (!ev) return json({ error: "bad signature" }, 400);
  const o = (ev.data || {}).object || {}, id = ev.type === "checkout.session.completed" ? o.subscription : /^customer\.subscription\./.test(ev.type) ? o.id : null;
  if (!id) return json({ ok: true, skipped: ev.type });
  try {
    const row = toRow(env, await stripe(env, "subscriptions/" + encodeURIComponent(id)));
    if (!row.user_id) row.user_id = o.client_reference_id || ((await db(env, `memberships?customer_id=eq.${encodeURIComponent(row.customer_id)}&select=user_id`))[0] || {}).user_id;
    if (!row.user_id) return json({ ok: true, skipped: "no TORCH account on it" });
    if (alive(row.status) && !row.tier) throw new Error("price id matches no plan"); // a 500 makes Stripe try again after the setting is fixed
    const old = (await db(env, `memberships?user_id=eq.${encodeURIComponent(row.user_id)}&select=subscription_id,status`))[0];
    if (old && old.subscription_id !== row.subscription_id && alive(old.status) && !alive(row.status)) return json({ ok: true, skipped: "an older subscription ended" });
    if (!row.tier) delete row.tier;
    await db(env, "memberships?on_conflict=user_id", { method: "POST", headers: { prefer: "resolution=merge-duplicates,return=minimal" }, body: JSON.stringify(row) });
    return json({ ok: true });
  } catch (e) { console.log(ev.type, e.message); return json({ error: "try again" }, 500); }
}
