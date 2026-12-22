// Workspace alert emails and the Friday / monthly PDF digest. Runs after the nightly build, when the keys exist:
//   SUPABASE_SECRET_KEY EMAIL_PROVIDER EMAIL_API_KEY EMAIL_FROM node scripts/alerts.mjs [--dry]
// --dry prints what would go out and sends nothing. Each person gets at most one mail a day, and only about new matches.
import fs from "node:fs";
import { db, rpc, SB_URL } from "../server/members.js";
import { digest, mail } from "../server/alerts.js";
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
// PDF digest: placeholder. team_settings.digest holds off | week | month. To finish it, print #onesheet-<key> for each artist on the
// shortlist with the Playwright browser CI already installs, then pass the files to send() as attachments [{ filename, content: base64 }].
console.log(`${sent} alert mails${dry ? " (dry run, nothing sent)" : ""}, ${failed} failed`);
if (failed) process.exit(1);
