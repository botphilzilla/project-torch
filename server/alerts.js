import { face, thumb } from "./mail.js";
// Workspace alert rules, the same rules the Workspace page shows (site/v2/workspace.js run()).
// rule = { sc: shortlist index or -1, g: genre or "All", f: "m" momentum | "dr" Daily rank | "sc" TORCH Score, v: number }
// radar row = [key, name, genre, country, stage, score, momentum, ?, spark, daily rank]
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
// One mail a day for everything that went off: rules on groups (hits) and rules on one artist, song or album (one).
export function alertMail(hits, one = [], faces = {}) {
  const show = (h, x) => h.f === "m" ? x[6].toFixed(2) + "×" : h.f === "sc" ? "Score " + x[5] : "#" + x[9], n = one.length + hits.reduce((a, h) => a + h.rows.length + h.more, 0), first = one[0] ? `${one[0].name}: ${one[0].say}` : `${hits[0].rows[0][1]} just matched your alert`;
  const parts = [...(one.length ? [{ h: "On your watchlist", rows: one.map(h => [h.name, h.say, "", h.href, h.pic]) }] : []), ...hits.map(h => ({ h: h.text, note: h.more ? `Showing 20, and ${h.more} more matched.` : "", rows: [...h.rows].sort((a, b) => h.f === "dr" ? a[9] - b[9] : h.f === "m" ? b[6] - a[6] : b[5] - a[5]).map(x => [x[1], [x[2], x[3]].filter(Boolean).join(", "), show(h, x), "https://torchcharts.com/#artist-" + encodeURIComponent(x[0]), face(faces[x[0]], x[1])]) }))];
  // the first alert is the big one, the rest follow
  const lead = { k: parts[0].h, row: parts[0].rows[0] }, body = parts.map((p, i) => i ? p : { ...p, h: "Also: " + p.h[0].toLowerCase() + p.h.slice(1), rows: p.rows.slice(1) }).filter(p => p.rows.length);
  return { lead, subject: n === 1 ? first : one[0] ? `${one[0].name} and ${n - 1} more alert${n === 2 ? "" : "s"}` : `${n} artists matched your alerts`, title: n === 1 ? "Your alert went off" : `${n} alerts went off`, intro: "From last night's TORCH update.", body };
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
    if (say) hits.push({ id: r.id, name: v.name, pic: (r.target_type === "song" && thumb(r.target_id.slice(r.target_id.lastIndexOf(".") + 1))) || face(x.sm[1], x.sm[0]), href: "https://torchcharts.com/" + v.href.split("-").map((p, i) => i ? encodeURIComponent(p) : p).join("-"), say });
  }
  return { hits, values };
}
