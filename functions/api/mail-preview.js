// The private preview only: /api/mail-preview?kind=alerts | briefing | pulse shows a sample of each member mail with last night's numbers.
// POST from someone signed in to My TORCH there sends that sample to their own address, and to nobody else's.
import { preview } from "../../server/team.js";
import { records, asof } from "../../server/signals.js";
import { digest, alertMail } from "../../server/alerts.js";
import { layout, briefing, pulse, stopUrl, face, HOME } from "../../server/mail.js";
import { json, user } from "../../server/members.js";
import { send } from "../../server/email.js";
async function sample(env, request, kind) {
  const get = async p => (await env.ASSETS.fetch(new Request(new URL(p, request.url)))).json(), day = await asof(env, request.url), m2 = f => get(`/d/m2/${f}.json`), faces = await get("/d/av.json").catch(() => null) || {}; let m;
  if (kind === "pulse") { const [radar, breakout, pairs, miles] = await Promise.all(["radar", "breakout", "pairs", "miles"].map(m2)); m = pulse({ radar, breakout, pairs, miles, faces }); }
  else if (kind === "briefing") m = briefing({ recs: await records(env, request.url, ["forrestfrank", "brandonlake", "lecrae"]), radar: await get("/d/m1/radar.json"), days: (await get("/onthisday.json").catch(() => ({}))).days, faces });
  else m = alertMail(digest({ lists: [], rules: [{ sc: -1, g: "Gospel", f: "m", v: 1.9 }] }, (await m2("radar")).l).hits.map(h => ({ ...h, rows: h.rows.slice(0, 4), more: 0 })), [{ name: "Brandon Lake", say: "up 12 spots to #47 (sample)", href: "https://torchcharts.com/#artist-brandonlake", pic: face(faces.brandonlake, "Brandon Lake") }], faces);
  return [m, day];
}
const which = request => { const k = new URL(request.url).searchParams.get("kind"); return ["briefing", "pulse"].includes(k) ? k : "alerts"; }, ADDRESS = "Sample address, City, State";
export async function onRequestGet({ request, env }) {
  if (!preview(request)) return new Response("Not found", { status: 404 });
  const kind = which(request), [m, day] = await sample(env, request, kind);
  return new Response(layout(kind, m, day, "#", ADDRESS).html.replace("cid:torch", "/brand/icon-192.png"), { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" } });
}
export async function onRequestPost({ request, env }) {
  if (!preview(request)) return new Response("Not found", { status: 404 });
  if (!env.EMAIL_API_KEY || !env.MEMBER_COOKIE_SECRET || !env.SUPABASE_SECRET_KEY) return json({ error: "EMAIL_API_KEY is not saved, or the preview was not rebuilt since" }, 501);
  try {
    const u = await user(env, request); if (!u || !u.email) return json({ error: "sign in" }, 401);
    const kind = which(request), [m, day] = await sample(env, request, kind), stop = (await stopUrl(env, u.id, kind)).replace(HOME, new URL("/", request.url).href);
    // the same press within five minutes is one mail
    await send({ ...env, EMAIL_PROVIDER: env.EMAIL_PROVIDER || "resend", EMAIL_FROM: env.EMAIL_FROM || "TORCH <alerts@mail.torchcharts.com>" }, { to: u.email, ...layout(kind, { ...m, subject: "[Test] " + m.subject }, day, stop, env.MAIL_ADDRESS || ADDRESS), key: `test-${kind}-${u.id}-${Math.floor(Date.now() / 3e5)}` });
    return json({ sent: kind });
  } catch (e) { console.log(e.message); return json({ error: e.message.startsWith("mail ") ? "the mail service answered " + e.message.slice(5) : "try again" }, 502); }
}
