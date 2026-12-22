// GET /api/studio/me : this member's plan, reviews used this month, their Team (if any) and whether the reviewer is switched on.
import { json, need, rpc } from "../../../server/members.js";
import { on } from "../../../server/studio.js";
import { ready } from "../../../server/llm.js";
export async function onRequestGet({ request, env }) {
  if (!await on(env, request.url)) return json({ error: "not found" }, 404);
  const g = await need(env, request, 2); if (g instanceof Response) return g;
  try { const q = (await rpc(env, "studio_quota", { uid: g.u.id, mail: g.u.email }))[0]; return json({ tier: q.tier, team: q.team, uid: g.u.id, used: q.used, limit: q.max_reviews, reviewer: ready(env) }); }
  catch (e) { return json({ error: "try again" }, 502); }
}
