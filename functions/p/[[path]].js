// GET /p/<team>/<page>: a Team's live one-sheet. The numbers are read at every open, so the page is always current.
// Checked here every time: the Team is paid up and the page is switched on. If not, a plain "paused" page and no data.
import { rpc } from "../../server/members.js";
import { records, asof, KEY } from "../../server/signals.js";
import { teamPage, cleanBrand } from "../../server/team.js";
import { sheet, paused, missing } from "../../server/page.js";
export async function onRequestGet({ request, env, params }) {
  const [t, s, more] = (params.path || []).map(x => String(x).toLowerCase()); if (!t || !s || more) return missing();
  try {
    const T = await teamPage(env, request, t); if (!T) return missing(); if (!T.active) return paused();
    let o; if (T.team === "demo") { const ks = s === "tour" ? ["philwickham", "brandonlake", "elevationworship"] : [s]; if (!KEY.test(s)) return missing(); o = { artist_slugs: ks, ...{ b: T.brand }, title: s === "tour" ? "Sample Tour Package" : "" }; }
    else { if (!/^[a-z0-9-]{1,80}$/.test(s)) return missing(); o = (await rpc(env, "team_sheet_open", { t: T.team, s }) || [])[0]; if (!o) return paused(); o.b = { name: (T.brand || {}).name, color: o.brand_color, logo: o.logo_url, foot: o.footer_text, agent: o.agent_contact }; }
    const rows = await records(env, request.url, o.artist_slugs); if (!rows.length) return missing();
    return sheet({ rows, brand: cleanBrand(o.b), asof: await asof(env, request.url), title: o.title || (rows.length > 1 && (T.brand || {}).name ? T.brand.name + " presents" : "") });
  } catch (e) { console.log("live sheet:", e.message); return paused(); }
}
