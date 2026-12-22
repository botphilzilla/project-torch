// Asks the site to send the member mails, a few people at a time (functions/api/cron/send-alerts.js). Runs at the end of the nightly update.
//   CRON_SECRET=... node scripts/alerts.mjs [--dry]
// Alerts go out after every update. The Weekly Fan Briefing and Industry Pulse Digest go out from Friday, Central time; the site
// remembers who already got this week's, so a missed Friday is made up on Saturday and nobody gets two.
const url = (process.env.SITE_URL || "https://torchcharts.com") + "/api/cron/send-alerts", dry = process.argv.includes("--dry");
if (!process.env.CRON_SECRET) { console.log("No CRON_SECRET: member mails are not switched on."); process.exit(0); }
const day = new Intl.DateTimeFormat("en-US", { timeZone: "America/Chicago", weekday: "short" }).format(new Date()); let bad = 0;
for (const kind of ["alerts", ...(["Fri", "Sat"].includes(day) || dry ? ["briefing", "pulse"] : [])]) {
  const t = { sent: 0, quiet: 0, failed: 0 }; let slips = 0;
  for (let n = 0; n < 2000; n++) {
    const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json", "x-cron-secret": process.env.CRON_SECRET }, body: JSON.stringify({ kind, dry, first: n === 0 }), redirect: "manual" }).catch(() => null), j = r && r.ok ? await r.json().catch(() => null) : null;
    if (!j) { const why = r ? r.status : "no answer"; if (r && [401, 403, 501].includes(r.status) || ++slips > 3) { console.log(`${kind}: stopped, ${why}`); bad++; break; } await new Promise(k => setTimeout(k, 5000 * slips)); continue; }
    slips = 0; for (const k in t) t[k] += j[k] || 0; if (j.failed && !j.sent && !j.quiet) { console.log(kind + ": stopped, the mail service is refusing"); break; } if (j.note) console.log(j.note); if (dry && j.subjects) console.log(j.subjects.join("\n")); if (!j.more) break;
  }
  console.log(`${kind}: ${t.sent} sent, ${t.quiet} with nothing to say, ${t.failed} failed`); if (t.failed) bad++;
}
if (bad) process.exit(1);
