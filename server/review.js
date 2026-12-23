// The YouTube reviewers' account on review.torchcharts.com (docs/review.md; Philip, Dec 23 2026: "make sure youtube-review has
// access to the highest tier"). The password page is functions/_middleware.js on main. After it says yes, the request is passed on to
// this build with a short-lived signature made with the server key that both sides already have. Only that signature opens anything here.
import { SB_URL, db, hmac, same } from "./members.js";
export const HEAD = "x-torch-review", EMAIL = "youtube-review@torchcharts.com"; // no mailbox: nothing is ever sent to it
const LIFE = 5 * 60e3;
export const signFor = async (env, now = Date.now()) => now + "." + await hmac(env.SUPABASE_SECRET_KEY, "torch-review:" + now);
export async function isReview(env, request, now = Date.now()) {
  const [at, sig] = String(request.headers.get(HEAD) || "").split(".");
  if (!env.SUPABASE_SECRET_KEY || !/^\d{13}$/.test(at) || !/^[0-9a-f]{64}$/.test(sig || "") || Math.abs(now - at) > LIFE) return false;
  return same(sig, await hmac(env.SUPABASE_SECRET_KEY, "torch-review:" + at));
}

// ---- what the account holds. Everything is made up except the artists; the page says so (site/v2/review.js).
const A = (k, n, g) => ({ t: "a", k, n, g });
const ART = [A("philwickham", "Phil Wickham", "Praise & Worship"), A("elevationworship", "Elevation Worship", "Praise & Worship"), A("forrestfrank", "Forrest Frank", "CCM / Pop"), A("skillet", "Skillet", "Rock & Metal"), A("lecrae", "Lecrae", "Hip-Hop"), A("annewilson", "Anne Wilson", "CCM / Pop")];
export const BRAND = { name: "Sample Booking Co.", logo: "", color: "#0F766E", foot: "Sample Booking Co. · samplebooking.example", agent: { n: "Jordan Sample", t: "Booking agent", e: "jordan@samplebooking.example", p: "" } };
export function sample(uid, now = Date.now()) {
  const day = n => new Date(now - n * 864e5).toISOString(), sheet = (slug, ks) => ({ team_id: uid, slug, artist_slugs: ks, brand_color: BRAND.color, footer_text: BRAND.foot, agent_contact: BRAND.agent });
  return [
    ["torchbearers", "user_id", { user_id: uid, name: "TORCH Sample", bio: "Sample account for app reviewers." }],
    ["workspaces", "owner", { owner: uid, data: { cur: 0, lists: [{ n: "Spring tour ideas", l: ART.slice(0, 4) }, { n: "Radio picks", l: ART.slice(2) }], rules: [{ sc: 0, g: "All", f: "dr", v: 50 }, { sc: -1, g: "Hip-Hop", f: "m", v: 1.5 }] } }],
    ["team_settings", "owner", { owner: uid, brand: BRAND, digest: "off" }],
    ["team_profiles", "team_id", { team_id: uid, slug: "sample-booking" }],
    ["team_one_sheets", "team_id,slug", [sheet("phil-wickham", ["philwickham"]), sheet("spring-tour", ["philwickham", "elevationworship", "forrestfrank"])]],
    ["team_seats", "owner,email", { owner: uid, email: BRAND.agent.e }],
    ["watchlist_alert_rules", "user_id,target_type,target_id,rule_type", [["philwickham", "enters_top_50", 50], ["skillet", "jumps_spots", 10], ["elevationworship", "new_church_adds", 5]].map(([target_id, rule_type, threshold]) => ({ user_id: uid, target_type: "artist", target_id, rule_type, threshold }))],
    ["user_follows", "user_id,artist_slug", [["skillet", 214, 41], ["forrestfrank", 163, 33], ["philwickham", 128, 26], ["annewilson", 305, 12]].map(([artist_slug, rank_at_follow, n]) => ({ user_id: uid, artist_slug, rank_at_follow, followed_at: day(n) }))],
    ["follows", "user_id,kind,key", ART.slice(0, 5).map(a => ({ user_id: uid, kind: "artist", key: a.k }))],
    ["member_looks", "user_id", { user_id: uid, theme: "ember", frame: "copper", founder: true }],
    ["member_prefs", "user_id", { user_id: uid, alerts: false }]
  ];
}
// Makes the account the first time, puts it on the Team plan, and adds the samples that are missing. What a reviewer changed stays.
// "trialing" opens everything but uses up no founding number, and no Stripe id is on the row, so there is nothing to charge or renew.
export async function reviewer(env) {
  const h = { apikey: env.SUPABASE_SECRET_KEY, "content-type": "application/json" }, post = (path, b) => fetch(SB_URL + "/auth/v1/admin/" + path, { method: "POST", headers: h, body: JSON.stringify(b) });
  await post("users", { email: EMAIL, email_confirm: true, user_metadata: { review: true } }).catch(() => null); // 422 = it is there already
  const r = await post("generate_link", { type: "magiclink", email: EMAIL }), j = await r.json().catch(() => ({})), p = j.properties || {};
  const uid = j.id || (j.user || {}).id, token_hash = j.hashed_token || p.hashed_token;
  if (!r.ok || !uid || !token_hash) throw new Error("reviewer sign-in " + r.status);
  await db(env, "memberships?on_conflict=user_id", { method: "POST", headers: { prefer: "resolution=merge-duplicates,return=minimal" }, body: JSON.stringify({ user_id: uid, tier: 3, plan: "review", status: "trialing", current_period_end: null, updated_at: new Date().toISOString() }) });
  const went = await Promise.allSettled(sample(uid).map(([t, key, rows]) => db(env, `${t}?on_conflict=${key}`, { method: "POST", headers: { prefer: "resolution=ignore-duplicates,return=minimal" }, body: JSON.stringify(rows) })));
  went.forEach(w => w.status === "rejected" && console.log("review sample:", w.reason.message)); // one missing sample never stops the sign-in
  return { email: EMAIL, token_hash };
}
