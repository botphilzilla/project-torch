// What TORCH's member mails look like and say. Dark, single column, and a plain-text version of each.
// Pictures are extras: every name, rank and score is text, so a mail reads the same with pictures off. They come from public addresses
// (YouTube and Deezer), the logo travels inside the mail. YouTube thumbnails stay whole: own shape, no crop, no rounding, nothing on top.
// Ranks, scores and multiples only, never view counts. body = [{ h, note, rows: [[name, detail, value, href, picture]] }]. lead = { k: small line above, row } is the big spot at the top.
import { hmac, same } from "./members.js";
import { photo } from "./signals.js";
import { LOGO } from "./logo.js";
export const HOME = "https://torchcharts.com/";
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const F = "font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif";
// Pictures: an artist's photo, a song's YouTube thumbnail, an album cover
export const face = (im, name) => ({ u: photo(im || "", 240), w: 56, h: 56, big: 112, round: true, a: String(name || "").trim()[0] || "" });
export const thumb = id => /^[\w-]{11}$/.test(id || "") ? { u: `https://i.ytimg.com/vi/${id}/mqdefault.jpg`, w: 96, h: 54, big: 320 } : null;
export const cover = c => /^[0-9a-f]{32}$/.test(c || "") ? { u: `https://e-cdns-images.dzcdn.net/images/cover/${c}/250x250-000000-80-0-0.jpg`, w: 72, h: 72, big: 112 } : null;
const pic = (p, w) => { const h = Math.round(w * p.h / p.w), r = p.round ? ";border-radius:50%" : ""; return p.u ? `<img src="${esc(p.u)}" width="${w}" height="${h}" alt="" style="display:block;border:0;width:${w}px;max-width:100%;height:${w > 200 ? "auto" : h + "px"};background:#24314D${r}">` : `<div style="${F};width:${w}px;height:${h}px;line-height:${h}px;text-align:center;background:#24314D;color:#F8FAFC;font-size:${Math.round(w * .4)}px;font-weight:700${r}">${esc(p.a)}</div>`; };
export const ABOUT = {
  alerts: { why: "You get this because you set alert rules in your TORCH Workspace.", manage: "#workspace-alerts", stop: "alert emails" },
  briefing: { why: "You get this because you switched on the Weekly Fan Briefing.", manage: "#perks", stop: "the Weekly Fan Briefing" },
  pulse: { why: "You get this because you switched on the Weekly Industry Pulse Digest.", manage: "#workspace-alerts", stop: "the Weekly Industry Pulse Digest" }
};
// The unsubscribe link carries the member's id, the kind of mail and a signature. It opens nothing else and never expires.
const sign = (env, uid, kind) => hmac(env.MEMBER_COOKIE_SECRET, `unsubscribe.${uid}.${kind}`);
export const stopUrl = async (env, uid, kind) => `${HOME}api/unsubscribe?u=${uid}&k=${kind}&s=${await sign(env, uid, kind)}`;
export const stopOk = async (env, uid, kind, s) => !!env.MEMBER_COOKIE_SECRET && !!ABOUT[kind] && /^[0-9a-f-]{36}$/.test(uid || "") && same(await sign(env, uid, kind), String(s || ""));

export function layout(kind, { subject, title, intro, lead, body }, asof, stop, address) {
  const A = ABOUT[kind], td = `${F};color:#F8FAFC`;
  const link = (href, h) => href ? `<a href="${esc(href)}" style="color:#F8FAFC;text-decoration:none">${h}</a>` : h;
  const row = ([name, detail, value, href, p]) => `<tr>${p ? `<td width="${p.w}" valign="top" style="padding:12px 14px 12px 0;border-top:1px solid #26334D">${link(href, pic(p, p.w))}</td>` : ""}<td${p ? "" : ' colspan="2"'} valign="${p ? "middle" : "top"}" style="${td};padding:12px 12px 12px 0;border-top:1px solid #26334D;font-size:16px;line-height:1.4">${href ? `<a href="${esc(href)}" style="color:#F8FAFC;font-weight:700;text-decoration:none">${esc(name)}</a>` : `<b>${esc(name)}</b>`}${detail ? `<br><span style="color:#A9B4C6;font-size:14px">${esc(detail)}</span>` : ""}</td><td align="right" valign="${p ? "middle" : "top"}" style="${td};padding:12px 0;border-top:1px solid #26334D;font-size:15px;font-weight:700;color:#FFB800;white-space:nowrap">${esc(value || "")}</td></tr>`;
  const big = () => { const [name, detail, value, href, p] = lead.row, wide = p && p.big > 200, words = `<div style="${F};color:#FFB800;font-size:14px;font-weight:700;padding-bottom:6px">${esc(lead.k)}</div><div style="${td};font-size:24px;line-height:1.2;font-weight:800">${link(href, esc(name))}</div>${detail ? `<div style="${F};color:#C3CCDA;font-size:15px;line-height:1.45;padding-top:6px">${esc(detail)}</div>` : ""}${value ? `<div style="${td};font-size:32px;line-height:1.1;font-weight:800;padding-top:10px">${esc(value)}</div>` : ""}`;
    return `<tr><td style="padding-top:22px"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#1B2742" style="background:#1B2742;border-radius:14px"><tr>${p && !wide ? `<td width="${p.big}" valign="middle" style="padding:20px 0 20px 20px">${link(href, pic(p, p.big))}</td>` : ""}<td valign="middle" style="padding:20px">${wide ? `<div style="padding-bottom:16px">${link(href, pic(p, p.big))}</div>` : ""}${words}</td></tr></table></td></tr>`; };
  const html = `<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark"><meta name="supported-color-schemes" content="dark"><title>${esc(subject)}</title></head><body style="margin:0;background:#0F172A" bgcolor="#0F172A"><div style="display:none;max-height:0;overflow:hidden">${esc(intro)}</div><table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#0F172A"><tr><td align="center" style="padding:28px 16px"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px"><tr><td style="${td};font-size:20px;font-weight:800;letter-spacing:.06em;padding-bottom:26px"><img src="cid:${LOGO.content_id}" width="36" height="36" alt="" style="vertical-align:middle;border-radius:8px;margin-right:10px">TORCH</td></tr><tr><td style="${td};font-size:28px;line-height:1.15;font-weight:800;padding-bottom:10px">${esc(title)}</td></tr><tr><td style="${td};color:#C3CCDA;font-size:16px;line-height:1.5;padding-bottom:8px">${esc(intro)}</td></tr>${lead ? big() : ""}${body.map(s => `<tr><td style="padding-top:26px">${s.h ? `<div style="${td};font-size:18px;font-weight:700;padding-bottom:${s.note ? 4 : 10}px">${esc(s.h)}</div>` : ""}${s.note ? `<div style="${td};color:#A9B4C6;font-size:14px;line-height:1.45;padding-bottom:10px">${esc(s.note)}</div>` : ""}<table role="presentation" width="100%" cellpadding="0" cellspacing="0">${s.rows.map(row).join("")}</table></td></tr>`).join("")}<tr><td style="padding:30px 0 8px"><a href="${HOME}${A.manage}" style="${F};display:inline-block;background:#FF6600;color:#0B1222;font-size:16px;font-weight:700;text-decoration:none;padding:13px 22px;border-radius:10px">${kind === "alerts" ? "Open My Alerts" : "Open TORCH"}</a></td></tr><tr><td style="${td};color:#A9B4C6;font-size:13px;line-height:1.6;border-top:1px solid #26334D;padding-top:20px">Ranks and scores by TORCH, from ${esc(nice(asof))}. ${esc(A.why)}<br><a href="${HOME}${A.manage}" style="color:#FFB800">Manage emails</a> &nbsp; <a href="${esc(stop)}" style="color:#FFB800">Unsubscribe</a>${address ? `<br>${esc(address)}` : ""}</td></tr></table></td></tr></table></body></html>`;
  const text = [title, intro, ...[...(lead ? [{ h: lead.k, rows: [lead.row] }] : []), ...body].map(s => [s.h, s.note, ...s.rows.map(r => `- ${r[0]}${r[2] ? ": " + r[2] : ""}${r[1] ? ` (${r[1]})` : ""}${r[3] ? `\n  ${r[3]}` : ""}`)].filter(Boolean).join("\n")), `Ranks and scores by TORCH, from ${nice(asof)}. ${A.why}\nManage emails: ${HOME}${A.manage}\nUnsubscribe: ${stop}${address ? "\n" + address : ""}`].join("\n\n");
  return { subject, html, text, attachments: [LOGO], tags: [kind], headers: { "List-Unsubscribe": `<${stop}>`, "List-Unsubscribe-Post": "List-Unsubscribe=One-Click" } };
}

const art = k => HOME + "#artist-" + encodeURIComponent(k), song = (k, i) => HOME + "#song-" + encodeURIComponent(k) + "." + i, x2 = n => Number(n).toFixed(2) + "×";
// A video title without the artist's own name and the "(Official Video)" part
const JUNK = "official|lyrics?|live|video|audio|visuali[sz]er|recording|stereo|hd|4k|ao vivo|en vivo";
export const clean = (t, a) => { const me = String(a).toLowerCase(), p = String(t).replace(new RegExp(`\\s*[([][^()\\[\\]]*(?:${JUNK})[^()\\[\\]]*(?:[)\\]]|$)`, "gi"), "").replace(/\s+official\s+(music\s+|lyric\s+)?(video|audio)\b/gi, "").split(/\s+[-–|]\s+|\s*\|\s*/).map(x => x.trim()).filter(x => x && x.toLowerCase() !== me && !new RegExp(`^(?:(?:${JUNK}|music|the)\\s*)+$`, "i").test(x)); return (p[0] || String(t)).replace(/\s+[-–]\s*$/, ""); };
const top = (l, n) => l.slice(0, n).sort((a, b) => b[6] - a[6]);
const nice = d => new Date(d + "T12:00:00Z").toLocaleDateString("en-US", { month: "long", day: "numeric", timeZone: "UTC" });
const placed = r => { const n = r.sm[4], w = r.sm[5]; return !n ? "Not in the daily chart" : !w ? "New on the daily chart" : n < w ? `Up ${w - n} since the day before` : n > w ? `Down ${n - w} since the day before` : "Holding"; };
// Torchbearer. recs = records of the artists they track, radar = d/m1/radar.json, days = onthisday.json's days, faces = d/av.json (artist key: photo)
export function briefing({ recs, radar, days, faces = {} }) {
  recs = [...recs].sort((a, b) => (a.sm[4] || 1e9) - (b.sm[4] || 1e9));
  const who = r => face(faces[r[0]], r[1]), mine = r => [r.sm[0], placed(r), r.sm[4] ? "#" + r.sm[4] : "–", art(r.k), face(r.sm[1], r.sm[0])], movers = top(radar.l, 5).map(r => [r[1], [r[2], r[3]].filter(Boolean).join(", "), x2(r[6]), art(r[0]), who(r)]);
  const own = recs.length && recs[0].sm[4], lead = own ? { k: "Your highest on the Daily chart", row: mine(recs[0]) } : { k: "This week's biggest mover", row: movers[0] };
  const body = [], back = Object.values(days || {}).flatMap(d => (d.r || []).map(r => ({ ...r, on: d.date }))).filter(r => r.age >= 5).sort((a, b) => (b.age % 5 === 0) - (a.age % 5 === 0) || (b.pop || 0) - (a.pop || 0))[0];
  const rest = recs.slice(own ? 1 : 0, 8); if (rest.length) body.push({ h: own ? "More artists you track" : "Artists you track", rows: rest.map(mine) });
  const go = own ? movers : movers.slice(1); if (go.length) body.push({ h: own ? "Biggest movers" : "More movers", note: "The top of Radar, by how far they are ahead of their own normal.", rows: go });
  if (back) body.push({ h: "Throwback", rows: [[back.ti, `${back.a}, released ${back.d.slice(0, 4)}`, `${back.age} years`, `${HOME}#album-${back.id}-${encodeURIComponent(back.k)}`, cover(back.c)]] });
  return { lead, subject: own ? `${recs[0].sm[0]} is #${recs[0].sm[4]} on the TORCH Daily chart` : `${top(radar.l, 5)[0][1]} leads this week's movers`, title: "Your weekly briefing", intro: recs.length ? "Where your artists stand, who is moving, and one worth another listen." : "Who is moving, and one worth another listen. Star artists on TORCH to see them here.", body };
}
// Pro and Team. radar, breakout, pairs, miles = the d/m2 files
export function pulse({ radar, breakout, pairs, miles, faces = {} }) {
  const lead6 = top(radar.l, 6).map(r => [r[1], [r[2], r[3], r[4]].filter(Boolean).join(", "), x2(r[6]), art(r[0]), face(faces[r[0]], r[1])]);
  const first = breakout.l.filter(r => r[4] !== "Christmas").sort((a, b) => b[6] - a[6]);
  return { lead: { k: "Leading Radar", row: lead6[0] }, subject: `${lead6[0][0]} leads Radar, ${first.length} songs breaking early`, title: "Industry Pulse", intro: "Who is accelerating, what is breaking before the Top 100, and what is about to cross a mark.", body: [
    ...(lead6.length > 1 ? [{ h: "Next on Radar", note: "Momentum against each artist's own normal.", rows: lead6.slice(1) }] : []),
    ...(first.length ? [{ h: "Breaking early", note: "Songs outside the Top 100 running well ahead of the field.", rows: first.slice(0, 6).map(r => [clean(r[2], r[3]), `${r[3]}${r[7] ? `, #${r[7]} today` : ""}`, x2(r[6]), song(r[1], r[0]), thumb(r[0])]) }] : []),
    { h: "Passages gaining", note: "Songs built on these passages, against the rest of the field.", rows: [...pairs.l].slice(0, 12).sort((a, b) => b[4] - a[4]).slice(0, 4).map(p => [p[0], p[6].slice(0, 2).map(s => `${clean(s[2], s[3])}, ${s[3]}`).join("; "), x2(p[4]), `${HOME}#bible-${String(p[1]).toLowerCase()}-${p[2]}`, p[6][0] && thumb(p[6][0][0])]) },
    ...(miles.l.length ? [{ h: "Next milestones", note: "At today's pace.", rows: miles.l.slice(0, 5).map(m => [clean(m.t, m.a), m.a, m.e < 1 ? "within a day" : `${Math.round(m.e)} day${Math.round(m.e) === 1 ? "" : "s"}`, song(m.k, m.i), thumb(m.i)]) }] : [])] };
}
