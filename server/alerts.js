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
