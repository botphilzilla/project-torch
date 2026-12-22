// POST /api/studio/review { draft_id } : private notes on one saved draft. Pro 25 a month, Team 100 a month shared (limits: studio_quota in
// supabase/migrations/2026_12_songwriter_studio.sql). The lyrics are read from the member's own saved draft, never from the request, so
// nobody can have someone else's draft reviewed. Nothing about the draft is logged. Charts, scores and Radar never read any of this.
import { json, need, rpc, db } from "../../../server/members.js";
import { ready } from "../../../server/llm.js";
import { on, review } from "../../../server/studio.js";
import { sections } from "../../../site/v2/songcheck.js";
const UUID = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
const SAY = { refused: ["The reviewer could not read this draft. No review was used.", 422], busy: ["The reviewer is busy. No review was used. Try again in a minute.", 503], setup: ["The reviewer is not switched on yet. No review was used.", 501] };
async function run({ request, env }) {
  if (!await on(env, request.url)) return json({ error: "not found" }, 404);
  const g = await need(env, request, 2); if (g instanceof Response) return g;
  const me = { uid: g.u.id, mail: g.u.email }, no = why => json({ error: why, say: SAY[why][0] }, SAY[why][1]);
  const id = (await request.json().catch(() => null) || {}).draft_id; if (!UUID.test(id || "")) return json({ error: "bad request" }, 400);
  let month = null;
  try {
    const d = (await rpc(env, "studio_draft_for", { ...me, did: id }) || [])[0]; if (!d) return json({ error: "not found", say: "That draft was not found. Save it, then try again." }, 404);
    if (sections(d.lyrics).flatMap(s => s.lines).length < 4) return json({ error: "too short", say: "Write at least four lines first. No review was used." }, 400);
    if (!ready(env)) return no("setup");
    month = await rpc(env, "studio_take", me);
    if (!month) { const q = (await rpc(env, "studio_quota", me))[0]; return json({ error: "limit", used: q.used, limit: q.max_reviews, say: `You have used all ${q.max_reviews} reviews this month. They reset on the 1st.` }, 429); }
    const r = await review(env, request.url, d); month = null; // from here the review is made, so it counts
    const row = { draft_id: d.id, user_id: g.u.id, ...r }, saved = await db(env, "songwriter_reviews", { method: "POST", headers: { prefer: "return=representation" }, body: JSON.stringify(row) }).catch(() => null);
    const q = (await rpc(env, "studio_quota", me).catch(() => []))[0] || {};
    return json({ review: saved ? saved[0] : { ...row, created_at: new Date().toISOString() }, saved: !!saved, used: q.used, limit: q.max_reviews });
  } catch (e) {
    if (month) await rpc(env, "studio_give_back", { ...me, m: month }).catch(() => {});
    if (e.why === "setup") console.error("studio review: check LLM_API_KEY and LLM_MODEL"); // no draft, no member
    return no(SAY[e.why] ? e.why : "busy");
  }
}
// finishes and saves even if the phone locks while it waits
export function onRequestPost(c) { const p = run(c); if (c.waitUntil) c.waitUntil(p.then(() => {}, () => {})); return p; }
