// POST /api/cron/send-alerts, called after the nightly build (scripts/alerts.mjs) with the CRON_SECRET in an x-cron-secret header.
// Body: { kind: "alerts" | "briefing" | "pulse", dry: true? }. Each call handles a few people and answers { sent, quiet, failed, more };
// the caller repeats while more is true. A free Cloudflare Function may make 50 outside calls and use 10 ms of processor time.
import { json, same, rpc } from "../../../server/members.js";
import { records } from "../../../server/signals.js";
import { digest, checkRules, ruleKey, alertMail } from "../../../server/alerts.js";
import { layout, briefing, pulse, stopUrl } from "../../../server/mail.js";
import { send } from "../../../server/email.js";
const LOT = 8, KINDS = ["alerts", "briefing", "pulse"];
const week = d => { const t = new Date(d + "T12:00:00Z"), day = (t.getUTCDay() + 6) % 7; t.setUTCDate(t.getUTCDate() - day); return "w" + t.toISOString().slice(0, 10); };
export async function onRequestPost({ request, env }) {
  const key = request.headers.get("x-cron-secret") || (request.headers.get("authorization") || "").replace(/^Bearer\s+/i, "");
  if (!env.CRON_SECRET || env.CRON_SECRET.length < 24 || !env.SUPABASE_SECRET_KEY || !env.MEMBER_COOKIE_SECRET) return json({ error: "not set up" }, 501);
  if (!same(key, env.CRON_SECRET)) return json({ error: "not allowed" }, 401);
  const b = await request.json().catch(() => ({})), kind = b.kind || "alerts", dry = b.dry === true; if (!KINDS.includes(kind)) return json({ error: "unknown kind" }, 400);
  // Until a mail service is chosen nothing is marked as sent, so the first real run starts clean. Weekly mails must carry a postal address (US law).
  const live = !!env.EMAIL_PROVIDER && env.EMAIL_PROVIDER !== "log"; if (!live && !dry) return json({ sent: 0, quiet: 0, failed: 0, more: false, note: "EMAIL_PROVIDER is not set, nothing was sent" });
  if (kind !== "alerts" && !env.MAIL_ADDRESS && !dry) return json({ error: "MAIL_ADDRESS is needed for weekly mails" }, 501);
  const get = async p => { const r = await env.ASSETS.fetch(new Request(new URL(p, request.url))); if (!r.ok) throw new Error("file " + p); return r.json(); };
  try {
    const { asof } = await get("/d/asof.json"), stamp = kind === "alerts" ? asof : week(asof);
    if (kind === "alerts" && !dry && b.first) await rpc(env, "team_pause_all", {});
    const who = await rpc(env, "mail_queue", { k: kind, st: stamp, lim: LOT, dry }) || [], out = { sent: 0, quiet: 0, failed: 0, more: !dry && who.length === LOT, ...(dry ? { subjects: [] } : {}) };
    if (!who.length) return json(out);
    const faces = await get("/d/av.json").catch(() => ({})); let S, all = null;
    if (kind === "alerts") S = { radar: await get("/d/m2/radar.json"), faces };
    if (kind === "briefing") S = { radar: await get("/d/m1/radar.json"), days: (await get("/onthisday.json").catch(() => ({}))).days, faces };
    if (kind === "pulse") { const [radar, breakout, pairs, miles] = await Promise.all(["radar", "breakout", "pairs", "miles"].map(f => get(`/d/m2/${f}.json`))); all = pulse({ radar, breakout, pairs, miles, faces }); }
    for (const w of who) {
      let m = all, vals = {}, went = [], seen = null;
      try {
        if (kind === "alerts") {
          const R = w.data.rules || [], ws = w.data.ws, recs = Object.fromEntries((await records(env, request.url, [...new Set(R.map(ruleKey))])).map(r => [r.k, r])), one = checkRules(R, recs), d = ws ? digest(ws.data, S.radar.l, (ws.seen || {}).r) : { hits: [], seen: null };
          vals = one.values; went = one.hits.map(h => h.id); seen = ws ? { asof, r: d.seen } : null; m = d.hits.length || one.hits.length ? alertMail(d.hits, one.hits, S.faces) : null;
        }
        if (kind === "briefing") m = briefing({ recs: await records(env, request.url, w.data.follows || []), ...S });
        if (dry) { if (m) out.subjects.push(m.subject); else out.quiet++; continue; }
        if (m) await send(env, { to: w.email, ...layout(kind, m, asof, await stopUrl(env, w.uid, kind), env.MAIL_ADDRESS), bulk: kind !== "alerts", key: `${kind}-${w.uid}-${stamp}` });
        out[m ? "sent" : "quiet"]++;
      } catch (e) { out.failed++; console.log(kind + " failed for one member: " + e.message); if (!dry) await rpc(env, "mail_done", { who: w.uid, k: kind, st: stamp, result: "failed" }).catch(() => {}); continue; }
      if (!dry) await rpc(env, "mail_done", { who: w.uid, k: kind, st: stamp, result: m ? "sent" : "none", vals, went, seen_now: seen }).catch(e => { out.failed++; console.log("not noted: " + e.message); });
    }
    return json(out);
  } catch (e) { console.log(e.message); return json({ error: "try again" }, 502); }
}
