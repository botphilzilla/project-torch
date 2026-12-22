// Stripe calls this when a membership starts, renews, changes or ends. The signature is checked first, then the subscription is
// read back from Stripe, so late, repeated or out-of-order calls all land on the same row.
// A full refund or a dispute stops access until the next paid period.
// Events to switch on in Stripe: checkout.session.completed, customer.subscription.created / updated / deleted / paused / resumed,
// invoice.paid, invoice.payment_failed, charge.refunded, charge.dispute.created.
import { json, db } from "../../server/members.js";
import { stripe, verify, toRow, alive, stopped, subOfPayment, subOfInvoice, testKey } from "../../server/stripe.js";
export async function onRequestPost({ request, env }) {
  if (!env.STRIPE_WEBHOOK_SECRET || !env.STRIPE_SECRET_KEY || !env.SUPABASE_SECRET_KEY) return json({ error: "not set up" }, 501);
  const raw = await request.text(), ev = await verify(env.STRIPE_WEBHOOK_SECRET, request.headers.get("stripe-signature"), raw).catch(() => null);
  if (!ev) return json({ error: "bad signature" }, 400);
  const o = (ev.data || {}).object || {}, T = ev.type, stop = T === "charge.dispute.created" ? "disputed" : T === "charge.refunded" && o.refunded ? "refunded" : "";
  try {
    const id = T === "checkout.session.completed" ? o.subscription : /^customer\.subscription\./.test(T) ? o.id : /^invoice\.(paid|payment_failed)$/.test(T) ? subOfInvoice(o) : stop ? await subOfPayment(env, o) : null;
    if (!id) return json({ ok: true, skipped: T });
    const row = toRow(env, await stripe(env, "subscriptions/" + encodeURIComponent(id)));
    if (!row.user_id) row.user_id = o.client_reference_id || ((await db(env, `memberships?customer_id=eq.${encodeURIComponent(row.customer_id)}&select=user_id`))[0] || {}).user_id;
    if (!row.user_id) return json({ ok: true, skipped: "no TORCH account on it" });
    if (alive(row.status) && !row.tier) throw new Error("price id matches no plan"); // a 500 makes Stripe try again after the setting is fixed
    const old = (await db(env, `memberships?user_id=eq.${encodeURIComponent(row.user_id)}&select=subscription_id,status,current_period_end`))[0], same = old && old.subscription_id === row.subscription_id;
    if (old && old.subscription_id !== row.subscription_id && alive(old.status) && !alive(row.status)) return json({ ok: true, skipped: "an older subscription ended" });
    if (stop && old && !same) return json({ ok: true, skipped: "an older subscription was " + stop });
    if (alive(row.status) && (stop || (same && stopped(old.status) && Date.parse(old.current_period_end) === Date.parse(row.current_period_end)))) row.status = stop || old.status;
    if (!row.tier) delete row.tier;
    let gone = false;
    await db(env, "memberships?on_conflict=user_id", { method: "POST", headers: { prefer: "resolution=merge-duplicates,return=minimal" }, body: JSON.stringify(row) }).catch(e => { if (/^supabase 409 /.test(e.message)) gone = true; else throw e; });
    if (gone) return json({ ok: true, skipped: "that TORCH account was deleted" }); // or Stripe would keep trying for days
    // Founding numbers are for real payments: the database hands one out when a paid row is saved, so a test payment gives it straight back.
    // Only one made in the last ten minutes, never the number of a real member who tries the test checkout.
    if (testKey(env)) await db(env, `member_badges?user_id=eq.${encodeURIComponent(row.user_id)}&created_at=gt.${new Date(Date.now() - 6e5).toISOString()}`, { method: "DELETE", headers: { prefer: "return=minimal" } });
    return json({ ok: true });
  } catch (e) { console.log(ev.type, e.message); return json({ error: "try again" }, 500); }
}
