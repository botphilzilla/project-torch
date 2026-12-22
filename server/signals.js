// TORCH's own signals about an artist, read fresh from the member files of the last nightly build (site/d/m2/a, made by
// scripts/v2_member_data.py). Ranks, scores, ratios and church counts only: no YouTube view count is in these files.
const pack = k => { let h = 0x811c9dc5; for (const b of new TextEncoder().encode(k)) { h ^= b; h = Math.imul(h, 0x01000193) >>> 0; } return (h & 127).toString(16).padStart(2, "0"); };
export const KEY = /^[^\s~,/\\?#%]{1,80}$/;
const file = async (env, url, path) => { const r = await env.ASSETS.fetch(new Request(new URL(path, url))); return r.ok ? r.json().catch(() => null) : null; };
// One artist's record. "phil-wickham" finds philwickham too.
export async function record(env, url, slug) {
  const s = String(slug || "").toLowerCase(); if (!KEY.test(s)) return null;
  for (const k of new Set([s, s.replace(/-/g, "")])) { const x = ((await file(env, url, `/d/m2/a/${pack(k)}.json`)) || {})[k]; if (x && x.sm) return { k, ...x }; }
  return null;
}
// Several at once; artists in the same packed file cost one read.
export async function records(env, url, keys) {
  const by = {}; for (const k of keys) if (KEY.test(k)) (by[pack(k)] = by[pack(k)] || []).push(k);
  const out = {}; await Promise.all(Object.entries(by).map(async ([f, ks]) => { const j = await file(env, url, `/d/m2/a/${f}.json`) || {}; for (const k of ks) if (j[k] && j[k].sm) out[k] = { k, ...j[k] }; }));
  return keys.map(k => out[k]).filter(Boolean);
}
export const asof = async (env, url) => ((await file(env, url, "/d/asof.json")) || {}).asof || "";
export const photo = (im, s = 240) => !im ? "" : im.startsWith("dz:") ? `https://e-cdns-images.dzcdn.net/images/artist/${im.slice(3)}/500x500-000000-80-0-0.jpg` : `https://yt3.googleusercontent.com/${im}=s${s}-c-k-c0x00ffffff-no-rj`;
const or = v => v || null;
export const move = r => { const [now, was] = [r.sm[4], r.sm[5]]; return !now ? { arrow: null, spots: null } : !was ? { arrow: "new", spots: null } : now < was ? { arrow: "up", spots: was - now } : now > was ? { arrow: "down", spots: now - was } : { arrow: "same", spots: 0 }; };
// 100 = moving with the field. days says how much of the window has really been measured so far.
export function velocity(r, n) {
  const v = (r.va || {})[n], f = ((r.cv || {}).f || [])[n === "7" ? 0 : 1];
  return v ? { index: f ? Math.round(100 * v[1] / f) : null, multiple: v[1], field: f || null, days_measured: v[0], window_days: +n } : null;
}
export const roster = r => ({ artist: r.sm[0], slug: r.k, genre: or(r.sm[2]), rank: or(r.sm[4]), peak: or(r.sm[6]), weeks_on_chart: r.sm[7], movement: move(r), url: "https://torchcharts.com/#artist-" + encodeURIComponent(r.k) });
export const signals = r => ({ ...roster(r), torch_score: r.si[0] ?? null, momentum: r.si[1] ?? null, stage: or(r.si[2]), velocity_7d: velocity(r, "7"), velocity_30d: velocity(r, "30"), genre_rank: r.sm[8] ? { genre: r.sm[2], rank: r.sm[8] } : null, region_rank: r.sm[9] ? { region: r.sm[3], rank: r.sm[9] } : null });
export function church(r) {
  const c = r.cu || {}, name = Object.fromEntries((r.ts || []).map(t => [t[0], t[1]]));
  return { artist: r.sm[0], slug: r.k, churches_30d: c.n || 0, new_churches_7d: c.new || 0, churches_read_30d: c.of || null, status: c.st || null, status_note: c.st ? undefined : "Not enough services read yet to call a direction",
    weekly: (c.w || []).map(w => ({ week_ending: w[0], churches: w[1], churches_read: w[2] })), scripture_pairings: (r.bp || []).slice(0, 8).map(b => ({ passage: b[1], song: name[b[0]] || null, video_id: b[0] })) };
}
