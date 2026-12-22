// Workspace alert emails and the Friday / monthly PDF digest. Runs after the nightly build, when the keys exist:
//   SUPABASE_SECRET_KEY EMAIL_PROVIDER EMAIL_API_KEY EMAIL_FROM node scripts/alerts.mjs [--dry]
// --dry prints what would go out and sends nothing. Each person gets at most one mail a day, and only about new matches.
import fs from "node:fs";
import { db, rpc, SB_URL } from "../server/members.js";
import { digest, mail, checkRules, ruleKey, ruleMail } from "../server/alerts.js";
import { send } from "../server/email.js";
const env = process.env, dry = process.argv.includes("--dry");
if (!env.SUPABASE_SECRET_KEY) { console.log("No SUPABASE_SECRET_KEY: alerts are not switched on."); process.exit(0); }
const R = JSON.parse(fs.readFileSync(new URL("../site/d/m2/radar.json", import.meta.url), "utf8"));
const who = async id => { const r = await fetch(`${SB_URL}/auth/v1/admin/users/${id}`, { headers: { apikey: env.SUPABASE_SECRET_KEY } }); return r.ok ? (await r.json()).email || "" : ""; };
let sent = 0, failed = 0;
for (let from = 0; ; from += 200) {
  const page = await db(env, `workspaces?select=owner,data,seen&order=owner&limit=200&offset=${from}`);
  for (const w of page) {
    try {
      if (w.seen.asof === R.asof || !(w.data.rules || []).length) continue;
      const to = await who(w.owner); if (!to || await rpc(env, "member_tier", { uid: w.owner, mail: to }) < 2) continue;
      const { hits, seen } = digest(w.data, R.l, w.seen.r);
      if (hits.length) { if (dry) console.log(mail(hits, R.asof).subject); else await send(env, { to, ...mail(hits, R.asof), key: `alert-${w.owner}-${R.asof}` }); sent++; }
      if (!dry) await db(env, "workspaces?owner=eq." + w.owner, { method: "PATCH", headers: { prefer: "return=minimal" }, body: JSON.stringify({ seen: { asof: R.asof, r: seen } }) });
    } catch (e) { failed++; console.log("one workspace failed: " + e.message); }
  }
  if (page.length < 200) break;
}
// Rules on one artist, song or album (Pro and Team). A rule's own row remembers where things stood, so nothing is sent twice.
const files = {}, pack = k => { let h = 0x811c9dc5; for (const b of new TextEncoder().encode(k)) { h ^= b; h = Math.imul(h, 0x01000193) >>> 0; } return (h & 127).toString(16).padStart(2, "0"); };
const rec = k => { const f = pack(k); if (!files[f]) try { files[f] = JSON.parse(fs.readFileSync(new URL(`../site/d/m2/a/${f}.json`, import.meta.url), "utf8")); } catch (e) { files[f] = {}; } return files[f][k]; };
const all = []; for (let from = 0; ; from += 1000) { const p = await db(env, `watchlist_alert_rules?active=is.true&select=*&order=user_id,id&limit=1000&offset=${from}`).catch(e => { console.log("alert rules: " + e.message); return []; }); all.push(...p); if (p.length < 1000) break; }
for (const uid of new Set(all.map(r => r.user_id))) {
  try {
    const mine = all.filter(r => r.user_id === uid), to = await who(uid); if (!to || await rpc(env, "member_tier", { uid, mail: to }) < 2) continue;
    const { hits, values } = checkRules(mine, Object.fromEntries(mine.map(r => [ruleKey(r), rec(ruleKey(r))])));
    if (hits.length) { if (dry) console.log(ruleMail(hits, R.asof).subject); else await send(env, { to, ...ruleMail(hits, R.asof), key: `rules-${uid}-${R.asof}` }); sent++; }
    const went = new Set(hits.map(h => h.id)); if (!dry) for (const r of mine) if (values[r.id] !== undefined && (values[r.id] !== r.last_value || went.has(r.id))) await db(env, "watchlist_alert_rules?id=eq." + r.id, { method: "PATCH", headers: { prefer: "return=minimal" }, body: JSON.stringify({ last_value: values[r.id], ...(went.has(r.id) ? { last_sent_at: new Date().toISOString() } : {}) }) });
  } catch (e) { failed++; console.log("one member's rules failed: " + e.message); }
}
// Weekly Fan Briefing: placeholder. member_prefs.briefing says who asked for it. It needs an email service (server/email.js) and a
// weekly run: top movers (d/radar.json), one release anniversary (onthisday.json) and the member's own follows (user_follows).
// PDF digest: placeholder. team_settings.digest holds off | week | month. To finish it, print #onesheet-<key> for each artist on the
// shortlist with the Playwright browser CI already installs, then pass the files to send() as attachments [{ filename, content: base64 }].
console.log(`${sent} alert mails${dry ? " (dry run, nothing sent)" : ""}, ${failed} failed`);
if (failed) process.exit(1);
