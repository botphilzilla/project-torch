// Workspace alert rules, the same rules the Workspace page shows (site/v2/workspace.js run()).
// rule = { sc: shortlist index or -1, g: genre or "All", f: "m" momentum | "dr" Daily rank | "sc" TORCH Score, v: number }
// radar row = [key, name, genre, country, stage, score, momentum, ?, spark, daily rank]
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const val = (r, x) => r.f === "m" ? x[6] : r.f === "sc" ? x[5] : x[9];
export function match(rule, ws, rows) {
  const list = rule.sc >= 0 ? (ws.lists || [])[rule.sc] : null; if (rule.sc >= 0 && !list) return [];
  const only = list && new Set(list.l.map(x => x.k));
  return rows.filter(x => (!only || only.has(x[0])) && (rule.g === "All" || x[2] === rule.g) && (v => v != null && v !== 0 && (rule.f === "dr" ? v <= rule.v : v >= rule.v))(val(rule, x)));
}
export const say = (r, ws) => `${r.sc >= 0 ? "Anyone on “" + ws.lists[r.sc].n + "”" : r.g === "All" ? "Any artist" : "Any " + r.g + " artist"} ${r.f === "dr" ? "enters the Daily top " + r.v : r.f === "m" ? "reaches " + r.v + "× momentum" : "reaches a TORCH Score of " + r.v}`;
// Only names that weren't there last time. seen = { "<rule as text>": [keys] } from the last run.
export function digest(ws, rows, seen = {}) {
  const out = [], now = {};
  for (const r of ws.rules || []) { const id = JSON.stringify([r.sc, r.g, r.f, r.v]), m = match(r, ws, rows); now[id] = m.map(x => x[0]); const was = new Set(seen[id] || []), fresh = m.filter(x => !was.has(x[0])); if (fresh.length) out.push({ text: say(r, ws), rows: fresh.slice(0, 20), more: Math.max(0, fresh.length - 20), f: r.f, r }); }
  return { hits: out, seen: now };
}
export function mail(hits, asof) {
  const show = (h, x) => h.f === "m" ? x[6].toFixed(2) + "×" : h.f === "sc" ? "Score " + x[5] : "#" + x[9], n = hits.reduce((a, h) => a + h.rows.length + h.more, 0);
  return { subject: n === 1 ? `${hits[0].rows[0][1]} just matched your alert` : `${n} artists matched your alerts`, tags: ["workspace-alert"],
    text: hits.map(h => h.text + "\n" + h.rows.map(x => `  ${x[1]}: ${show(h, x)}  https://torchcharts.com/#artist-${x[0]}`).join("\n") + (h.more ? `\n  and ${h.more} more` : "")).join("\n\n") + `\n\nTORCH numbers from ${asof}. Change your alerts: https://torchcharts.com/#workspace-alerts`,
    html: `<div style="font:16px/1.5 system-ui,sans-serif;color:#0F172A;max-width:560px;margin:auto">${hits.map(h => `<h2 style="font-size:18px;margin:24px 0 8px">${esc(h.text)}</h2><table style="width:100%;border-collapse:collapse">${h.rows.map(x => `<tr><td style="padding:8px 0;border-top:1px solid #E2E8F0"><a style="color:#C2410C" href="https://torchcharts.com/#artist-${encodeURIComponent(x[0])}">${esc(x[1])}</a></td><td style="padding:8px 0;border-top:1px solid #E2E8F0;text-align:right">${esc(show(h, x))}</td></tr>`).join("")}</table>${h.more ? `<p>and ${h.more} more</p>` : ""}`).join("")}<p style="color:#64748B;font-size:14px;margin-top:28px">TORCH numbers from ${esc(asof)}. <a href="https://torchcharts.com/#workspace-alerts">Change your alerts</a></p></div>` };
}

// ---- rules on one artist, song or album (table watchlist_alert_rules) ----
// recs = { artist key: record from d/m2/a }. target_id: artist "key", song "key.videoId", album "releaseId-key".
// The first look at a rule only remembers where things stand, so switching one on never sends old news.
export const ruleKey = r => r.target_type === "song" ? r.target_id.slice(0, r.target_id.lastIndexOf(".")) : r.target_type === "album" ? r.target_id.slice(r.target_id.indexOf("-") + 1) : r.target_id;
function look(r, x) {
  if (r.target_type === "artist") return { rank: x.sm[4], add: (x.cu || {}).new || 0, name: x.sm[0], href: "#artist-" + ruleKey(r) };
  const rk = i => ((x.rk || {})[i] || [0])[0], s = i => (((x.cu || {}).s || {})[i] || [0, 0])[1];
  if (r.target_type === "song") { const i = r.target_id.slice(r.target_id.lastIndexOf(".") + 1), t = (x.ts || []).find(t => t[0] === i); return { rank: rk(i), add: s(i), name: t ? t[1] : "A song by " + x.sm[0], href: "#song-" + r.target_id }; }
  const ids = (x.al || {})[r.target_id.split("-")[0]] || [], l = ids.map(rk).filter(Boolean); return { rank: l.length ? Math.min(...l) : 0, add: Math.max(0, ...ids.map(s)), name: "An album by " + x.sm[0], href: "#album-" + r.target_id };
}
export function checkRules(rules, recs, now = new Date()) {
  const hits = [], values = {};
  for (const r of rules) {
    const x = recs[ruleKey(r)]; if (!x || !x.sm) continue; const v = look(r, x), rank = v.rank || 1001, was = r.last_value; let say = "";
    if (r.rule_type === "new_church_adds") { values[r.id] = v.add; if (v.add >= r.threshold && !(r.last_sent_at && now - new Date(r.last_sent_at) < 7 * 864e5)) say = `${v.add} new churches sang ${r.target_type === "artist" ? "their songs" : "it"} this week`; }
    else { values[r.id] = rank; if (was != null && r.rule_type === "enters_top_50" && rank <= r.threshold && was > r.threshold) say = `now #${rank}, inside the Top ${r.threshold}`; if (was != null && r.rule_type === "jumps_spots" && was <= 1000 && was - rank >= r.threshold) say = `up ${was - rank} spots to #${rank}`; }
    if (say) hits.push({ id: r.id, name: v.name, href: "https://torchcharts.com/" + v.href.split("-").map((p, i) => i ? encodeURIComponent(p) : p).join("-"), say });
  }
  return { hits, values };
}
export const ruleMail = (hits, asof) => ({ subject: hits.length === 1 ? `${hits[0].name}: ${hits[0].say}` : `${hits.length} of your alerts went off`, tags: ["watch-rule"], text: hits.map(h => `${h.name}: ${h.say}\n  ${h.href}`).join("\n\n") + `\n\nTORCH numbers from ${asof}. Change your alerts: https://torchcharts.com/#workspace-alerts`,
  html: `<div style="font:16px/1.5 system-ui,sans-serif;color:#0F172A;max-width:560px;margin:auto">${hits.map(h => `<p style="margin:0;padding:12px 0;border-top:1px solid #E2E8F0"><a style="color:#C2410C;font-weight:700" href="${esc(h.href)}">${esc(h.name)}</a><br>${esc(h.say)}</p>`).join("")}<p style="color:#64748B;font-size:14px;margin-top:28px">TORCH numbers from ${esc(asof)}. <a href="https://torchcharts.com/#workspace-alerts">Change your alerts</a></p></div>` });
