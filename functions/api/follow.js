// POST { artists: [key, ...] } from a member -> TORCH writes today's date and rank next to each one. The time and the rank come
// from here, never from the page, and an artist already on the list keeps its first date. That is what makes the card proof.
import { json, user, tierOf, db } from "../../server/members.js";
import { KEY, records } from "../../server/signals.js";
export async function onRequestPost({ request, env }) {
  if (!env.SUPABASE_SECRET_KEY) return json({ error: "not set up" }, 501);
  let b; try { b = JSON.parse((await request.text()).slice(0, 9000)); } catch (e) { return json({ error: "bad request" }, 400); }
  const ks = [...new Set((Array.isArray(b && b.artists) ? b.artists : []).map(String))].filter(k => KEY.test(k)).slice(0, 40);
  try {
    const u = await user(env, request); if (!u) return json({ error: "sign in" }, 401); if (await tierOf(env, u) < 1) return json({ error: "membership", need: 1 }, 402);
    const rows = (await records(env, request.url, ks)).map(r => ({ user_id: u.id, artist_slug: r.k, rank_at_follow: r.sm[4] || null }));
    if (rows.length) await db(env, "user_follows?on_conflict=user_id,artist_slug", { method: "POST", headers: { prefer: "resolution=ignore-duplicates,return=minimal" }, body: JSON.stringify(rows) });
    return json({ follows: await db(env, `user_follows?user_id=eq.${u.id}&select=artist_slug,followed_at,rank_at_follow&order=followed_at.desc&limit=500`) });
  } catch (e) { return json({ error: "try again" }, 502); }
}
