// GET /api/studio/scripture-gaps?testament=OT|NT&book=LUK&tone=hope&saturation=unwritten|low|moderate&limit=40&offset=0
// "Unwritten Scripture": passages churches are naming in their video titles and descriptions, next to how many songs on TORCH use them.
// Pro and Team only. Everyone else gets the one sample passage. Built nightly by scripts/studio_data.py.
import { json, need, db } from "../../../server/members.js";
import { preview } from "../../../server/team.js";
import { on, file, gaps, challenge, monday } from "../../../server/studio.js";
export async function onRequestGet({ request, env }) {
  if (!await on(env, request.url)) return json({ error: "not found" }, 404);
  const url = new URL(request.url), g = await need(env, request, 2), open = !(g instanceof Response);
  if (!open && !preview(request)) return json({ ...await g.json(), sample: ((await file(env, url, "/d/studio.json")) || {}).sample || null }, g.status);
  const d = await file(env, url, "/d/m2/studio.json"); if (!d) return json({ error: "try again" }, 502);
  // a missing table or row is not a reason to hold back the list: the week then gets a passage from the top of it
  const wk = monday(), row = open ? ((await db(env, `weekly_gap_challenges?week_start=eq.${wk}&select=week_start,scripture_ref,theme,suggested_genre,suggested_bpm,prompt_text`).catch(() => null)) || [])[0] : null;
  return json({ ...gaps(d, url.searchParams), challenge: challenge(d, row, wk) });
}
