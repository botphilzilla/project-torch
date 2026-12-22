// The Team API: private and read-only. Authorization: Bearer torch_live_...
//   GET /api/v1/roster | /artist/:slug/signals | /artist/:slug/church | /one-sheet/:slug
// Each request looks the key up by its fingerprint, checks the Team is paid up, and counts against the key's speed limit.
// It answers only for artists on the Team's own shortlists, so nobody can walk through the whole database.
import { json, rpc, db } from "../../../server/members.js";
import { record, records, roster, signals, church, asof } from "../../../server/signals.js";
import { TEAM, sha, preview, teamPage, artistsOf } from "../../../server/team.js";
const SITE = "https://torchcharts.com";
const allow = o => ({ "access-control-allow-origin": o, "access-control-allow-headers": "authorization", "access-control-allow-methods": "GET", "access-control-max-age": "3600", vary: "origin" });
// A browser asks first, without the key. The real answer is still refused unless the key allows that website.
export const onRequestOptions = ({ request }) => !TEAM.api ? json({ error: "not found" }, 404) : new Response(null, { status: 204, headers: allow(request.headers.get("origin") || "null") });
export async function onRequest({ request, env, params }) {
  if (!TEAM.api) return json({ error: "not found" }, 404);
  const O = request.headers.get("origin"), own = new URL(request.url).origin, no = (status, error, h = {}) => json({ error }, status, { ...(O ? allow(O) : {}), ...h });
  if (request.method !== "GET") return no(405, "Read-only: use GET", { allow: "GET" });
  let T, h = {};
  try {
    if (preview(request) && request.headers.get("x-torch-demo") === "1") T = await teamPage(env, request, "demo"); // sample answers for the preview's API tab
    else {
      if (!env.SUPABASE_SECRET_KEY) return no(501, "The Team API is not open yet");
      const key = ((request.headers.get("authorization") || "").match(/^Bearer\s+(torch_live_[A-Za-z0-9]{40})$/) || [])[1]; if (!key) return no(401, "Missing or invalid API key", { "www-authenticate": "Bearer" });
      const u = (await rpc(env, "team_key_use", { h: await sha(key) }) || [])[0];
      if (!u || u.state === "none") return no(401, "Missing or invalid API key", { "www-authenticate": "Bearer" });
      if (u.state === "unpaid") return no(402, "Team subscription inactive");
      if (O && O !== own && !(u.origins || []).includes(O)) return no(403, "This website is not on the key's allowed list");
      h = { "x-ratelimit-limit": String(u.max_per_min), "x-ratelimit-remaining": String(Math.max(0, u.max_per_min - u.used)) };
      if (u.state !== "ok") return no(429, "Too many requests. Try again in a minute", { ...h, "retry-after": String(60 - new Date().getUTCSeconds()) });
      const p = (await db(env, `team_profiles?team_id=eq.${u.team}&select=slug`))[0], w = (await db(env, `workspaces?owner=eq.${u.team}&select=lists:data->lists`))[0];
      T = { team: u.team, slug: p && p.slug, lists: w && w.lists };
    }
    const P = params.path || [], mine = artistsOf(T.lists), url = request.url, yes = async d => json({ asof: await asof(env, url), ...d }, 200, { ...h, ...(O ? allow(O) : {}), "cache-control": "private, max-age=300", vary: "origin, authorization" });
    if (P.length === 1 && P[0] === "roster") return yes({ artists: (await records(env, url, mine)).map(roster) });
    if (P.length === 3 && P[0] === "artist" && (P[2] === "signals" || P[2] === "church")) {
      const r = await record(env, url, P[1]); if (!r) return no(404, "No artist at that slug", h);
      if (!mine.includes(r.k)) return no(403, "Add this artist to a Team shortlist first", h);
      return yes(P[2] === "signals" ? signals(r) : church(r));
    }
    if (P.length === 2 && P[0] === "one-sheet") {
      const s = String(P[1]).toLowerCase(); if (!/^[a-z0-9-]{1,80}$/.test(s)) return no(404, "No live one-sheet at that slug", h);
      const o = T.team === "demo" ? (mine.includes(s) ? { slug: s, artist_slugs: [s], brand_color: T.brand.color, footer_text: T.brand.foot, is_active: true } : null) : (await db(env, `team_one_sheets?team_id=eq.${T.team}&slug=eq.${s}&select=slug,artist_slugs,brand_color,footer_text,is_active,updated_at`))[0];
      if (!o) return no(404, "No live one-sheet at that slug", h);
      const t = T.slug || "demo", l = await records(env, url, o.artist_slugs);
      return yes({ slug: o.slug, live: o.is_active, url: `${SITE}/p/${t}/${o.slug}`, brand: { color: o.brand_color, footer: o.footer_text }, artists: l.map(r => ({ ...signals(r), badge_url: `${SITE}/embed/team/${t}/${encodeURIComponent(r.k)}/badge.svg`, embed_url: `${SITE}/embed/team/${t}/${encodeURIComponent(r.k)}` })) });
    }
    return no(404, "No such endpoint", h);
  } catch (e) { console.log("team api:", e.message); return no(502, "Try again shortly", h); }
}
