// GET /embed/team/<team>/<artist> | /roster | /<artist>/badge.svg : white-label cards for a Team's own websites.
// Two locks on where a card runs: this check of the page asking for it, and frame-ancestors, which the browser itself enforces.
// A Team that is not paid up gets a neutral card with a normal 200 answer, so nothing on the host page breaks.
import { record, records } from "../../../server/signals.js";
import { TEAM, teamPage, artistsOf, cleanBrand } from "../../../server/team.js";
import { embedArtist, embedRoster, embedPaused, embedOff, embedNone, badge } from "../../../server/page.js";
export async function onRequestGet({ request, env, params }) {
  if (!TEAM.api) return new Response("Not found", { status: 404, headers: { "cache-control": "no-store" } });
  const [t, a, b, more] = (params.path || []).map(x => String(x).toLowerCase()), pic = b === "badge.svg"; if (!t || !a || more || (b && !pic)) return embedNone();
  try {
    const T = await teamPage(env, request, t); if (!T) return pic ? badge(null) : embedNone(); if (!T.active) return pic ? badge(null) : embedPaused();
    const own = new URL(request.url).origin, ok = [own, ...(T.origins || [])]; let from = ""; try { from = new URL(request.headers.get("referer") || "").origin; } catch (e) {}
    if (!pic && from && !ok.includes(from)) return embedOff();
    const mine = artistsOf(T.lists), B = { ...cleanBrand(T.brand), showAgent: new URL(request.url).searchParams.get("agent") === "1" }, o = { frame: ok.join(" ") };
    if (a === "roster" && !pic) return embedRoster(await records(env, request.url, mine.slice(0, 25)), B, o);
    const r = await record(env, request.url, a); if (!r || !mine.includes(r.k)) return pic ? badge(null) : embedNone();
    return pic ? badge(r) : embedArtist(r, B, o);
  } catch (e) { console.log("embed:", e.message); return pic ? badge(null) : embedPaused(); }
}
