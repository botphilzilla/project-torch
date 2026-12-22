// The private preview only: /api/mail-preview?kind=alerts | briefing | pulse shows a sample of each member mail with last night's numbers.
import { preview } from "../../server/team.js";
import { records, asof } from "../../server/signals.js";
import { digest, alertMail } from "../../server/alerts.js";
import { layout, briefing, pulse } from "../../server/mail.js";
export async function onRequestGet({ request, env }) {
  if (!preview(request)) return new Response("Not found", { status: 404 });
  const kind = new URL(request.url).searchParams.get("kind") || "alerts", get = async p => (await env.ASSETS.fetch(new Request(new URL(p, request.url)))).json(), day = await asof(env, request.url), m2 = f => get(`/d/m2/${f}.json`); let m;
  if (kind === "pulse") { const [radar, breakout, pairs, miles] = await Promise.all(["radar", "breakout", "pairs", "miles"].map(m2)); m = pulse({ radar, breakout, pairs, miles }); }
  else if (kind === "briefing") m = briefing({ recs: await records(env, request.url, ["forrestfrank", "brandonlake", "lecrae"]), radar: await get("/d/m1/radar.json"), days: (await get("/onthisday.json").catch(() => ({}))).days });
  else m = alertMail(digest({ lists: [], rules: [{ sc: -1, g: "Gospel", f: "m", v: 1.9 }] }, (await m2("radar")).l).hits.map(h => ({ ...h, rows: h.rows.slice(0, 4), more: 0 })), [{ name: "Brandon Lake", say: "up 12 spots to #47 (sample)", href: "https://torchcharts.com/#artist-brandonlake" }]);
  return new Response(layout(kind, m, day, "#", "Sample address, City, State").html, { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" } });
}
