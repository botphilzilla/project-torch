// The people in the site_admins table only. GET -> every feature with its choices, ratings and latest comments (no names attached).
// POST { id, status?, min_tier?, default_enabled? } -> moves a feature along.
import { json, user, db, rpc } from "../../../server/members.js";
import { isAdmin, STATUS, TIER, ID } from "../../../server/labs.js";
export async function onRequest({ request, env }) {
  if (!env.SUPABASE_SECRET_KEY) return json({ error: "not set up" }, 501);
  if (!["GET", "POST"].includes(request.method)) return json({ error: "method" }, 405);
  try {
    const u = await user(env, request); if (!u) return json({ error: "sign in" }, 401); if (!await isAdmin(env, u)) return json({ error: "not found" }, 404);
    if (request.method === "POST") {
      let b; try { b = JSON.parse((await request.text()).slice(0, 2000)); } catch (e) { return json({ error: "bad request" }, 400); }
      const p = {}; if (!b || !ID.test(b.id || "")) return json({ error: "bad request" }, 400);
      if (b.status !== undefined) { if (!STATUS.includes(b.status)) return json({ error: "bad status" }, 400); p.status = b.status; }
      if (b.min_tier !== undefined) { if (!TIER.includes(b.min_tier)) return json({ error: "bad tier" }, 400); p.min_tier = b.min_tier; }
      if (b.default_enabled !== undefined) { if (typeof b.default_enabled !== "boolean") return json({ error: "bad request" }, 400); p.default_enabled = b.default_enabled; }
      if (!Object.keys(p).length) return json({ error: "nothing to change" }, 400);
      const r = await db(env, `feature_flags?id=eq.${b.id}`, { method: "PATCH", headers: { prefer: "return=representation" }, body: JSON.stringify(p) });
      if (!r || !r.length) return json({ error: "no such feature" }, 404);
    }
    return json({ features: await rpc(env, "labs_summary", {}) });
  } catch (e) { return json({ error: "try again" }, 502); }
}
