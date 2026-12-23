// The Team dashboard's own calls (site/v2/teamapi.js). GET = everything to show, POST { do, ... } = one change.
// Anyone on the Team can make live one-sheets. Keys, allowed websites and the Team's address belong to the owner.
import { json, user, rpc, db } from "../../server/members.js";
import { TEAM, TERMS, sha, newKey, slugOf, origin, artistsOf, cleanBrand } from "../../server/team.js";
import { KEY, records } from "../../server/signals.js";
const q = encodeURIComponent, UUID = /^[0-9a-f-]{36}$/, min = { prefer: "return=minimal" };
async function who(env, request) { const u = await user(env, request); if (!u) return [null, null]; return [u, await rpc(env, "team_of", { uid: u.id, mail: u.email })]; }
async function show(env, u, t) {
  const [p, b, w, sheets, keys, use, seats] = await Promise.all([db(env, `team_profiles?team_id=eq.${t}&select=slug,allowed_origins`), db(env, `team_settings?owner=eq.${t}&select=brand,digest`), db(env, `workspaces?owner=eq.${t}&select=lists:data->lists`),
    db(env, `team_one_sheets?team_id=eq.${t}&select=id,slug,artist_slugs,is_active,opens,updated_at&order=created_at.desc&limit=100`), db(env, `team_api_keys?team_id=eq.${t}&select=id,label,key_prefix,rate_limit_per_min,last_used_at,is_active,created_at&order=created_at.desc&limit=20`), rpc(env, "team_usage", { t }), u.id === t ? db(env, `team_seats?owner=eq.${t}&select=email&order=created_at`) : []]);
  const U = Object.fromEntries((use || []).map(x => [x.key_id, x]));
  return { owner: u.id === t, team: { brand: (b[0] || {}).brand || {}, digest: (b[0] || {}).digest || "off", seats: (seats || []).map(s => s.email) }, terms: TERMS, slug: (p[0] || {}).slug || "", suggest: slugOf(((b[0] || {}).brand || {}).name) || "team-" + t.slice(0, 6), origins: (p[0] || {}).allowed_origins || [], artists: artistsOf((w[0] || {}).lists), sheets, keys: keys.map(k => ({ ...k, day: +(U[k.id] || {}).day || 0, over: +(U[k.id] || {}).over || 0 })) };
}
export async function onRequest({ request, env }) {
  if (!env.SUPABASE_SECRET_KEY) return json({ error: "not set up" }, 501);
  if (!["GET", "POST"].includes(request.method)) return json({ error: "method" }, 405);
  try {
    const [u, t] = await who(env, request); if (!u) return json({ error: "sign in" }, 401); if (!t) return json({ error: "membership", need: 3 }, 403);
    if (request.method === "GET") return json(await show(env, u, t));
    const raw = await request.text(); if (raw.length > 20000) return json({ error: "too big" }, 413);
    let b; try { b = JSON.parse(raw); } catch (e) { return json({ error: "bad request" }, 400); }
    const bad = (error, status = 400) => json({ error }, status), owner = u.id === t, profile = async () => (await db(env, `team_profiles?team_id=eq.${t}&select=slug,allowed_origins`))[0], done = async (extra = {}) => json({ ...await show(env, u, t), ...extra });
    if (/^(address|origins|key\.)/.test(b.do) && !owner) return bad("Only the Team's owner can change this", 403);
    if (!TEAM.api && ["origins", "key.new"].includes(b.do)) return bad("not found", 404);
    if (b.do === "address") {
      const s = slugOf(b.slug); if (s.length < 3 || s.length > 40) return bad("Use 3 to 40 letters or numbers");
      if (["demo", "demo-paused", "torch", "team", "roster", "admin", "api"].includes(s) || ((await db(env, `team_profiles?slug=eq.${s}&select=team_id`))[0] || { team_id: t }).team_id !== t) return bad("That address is taken");
      await db(env, "team_profiles?on_conflict=team_id", { method: "POST", headers: { prefer: "resolution=merge-duplicates,return=minimal" }, body: JSON.stringify({ team_id: t, slug: s, updated_at: new Date().toISOString() }) });
      return done();
    }
    if (b.do === "origins") {
      const l = (Array.isArray(b.origins) ? b.origins : []).map(x => String(x).trim()).filter(Boolean), o = [...new Set(l.map(origin))]; if (o.includes("")) return bad("Use full website addresses, like https://youragency.com"); if (o.length > 3) return bad("Up to 3 websites");
      if (!await profile()) return bad("Pick your Team's address first");
      await db(env, `team_profiles?team_id=eq.${t}`, { method: "PATCH", headers: min, body: JSON.stringify({ allowed_origins: o, updated_at: new Date().toISOString() }) });
      await db(env, `team_api_keys?team_id=eq.${t}`, { method: "PATCH", headers: min, body: JSON.stringify({ allowed_origins: o }) });
      return done();
    }
    if (b.do === "key.new") {
      if (b.terms !== true) return bad("Accept the terms first"); const p = await profile(); if (!p) return bad("Pick your Team's address first");
      if ((await db(env, `team_api_keys?team_id=eq.${t}&is_active=is.true&select=id`)).length >= 2) return bad("You have 2 active keys. Revoke one first");
      const key = newKey();
      await db(env, "team_api_keys", { method: "POST", headers: min, body: JSON.stringify({ team_id: t, label: String(b.label || "").slice(0, 60), key_prefix: key.slice(0, 15), key_hash: await sha(key), allowed_origins: p.allowed_origins, terms_accepted_at: new Date().toISOString() }) });
      return done({ key }); // the only time the key itself is ever sent
    }
    if (b.do === "key.revoke") { if (!UUID.test(b.id || "")) return bad("bad request"); await db(env, `team_api_keys?team_id=eq.${t}&id=eq.${b.id}`, { method: "PATCH", headers: min, body: JSON.stringify({ is_active: false }) }); return done(); }
    if (b.do === "sheet.save") {
      const ks = [...new Set((Array.isArray(b.artists) ? b.artists : []).map(String))]; if (![1, 3, 4, 5].includes(ks.length) || ks.some(k => !KEY.test(k))) return bad("Pick 1 artist, or 3 to 5 for a tour package");
      if (!await profile()) return bad("Pick your Team's address first"); const found = await records(env, request.url, ks); if (found.length !== ks.length) return bad("One of those artists has no TORCH numbers yet");
      const s = slugOf(b.slug || (ks.length === 1 ? found[0].sm[0] : "tour-package")) || slugOf(ks[0]) || "artist", B = cleanBrand(((await db(env, `team_settings?owner=eq.${t}&select=brand`))[0] || {}).brand);
      if ((await db(env, `team_one_sheets?team_id=eq.${t}&select=id&limit=100`)).length >= 100 && !(await db(env, `team_one_sheets?team_id=eq.${t}&slug=eq.${s}&select=id`)).length) return bad("Up to 100 live one-sheets");
      await db(env, "team_one_sheets?on_conflict=team_id,slug", { method: "POST", headers: { prefer: "resolution=merge-duplicates,return=minimal" }, body: JSON.stringify({ team_id: t, slug: s, artist_slugs: ks, brand_color: B.color, logo_url: B.logo, footer_text: B.foot, agent_contact: B.agent, is_active: true, updated_at: new Date().toISOString() }) });
      return done({ saved: s });
    }
    if (b.do === "sheet.on" || b.do === "sheet.off") { if (!UUID.test(b.id || "")) return bad("bad request"); await db(env, `team_one_sheets?team_id=eq.${t}&id=eq.${q(b.id)}`, { method: "PATCH", headers: min, body: JSON.stringify({ is_active: b.do === "sheet.on", updated_at: new Date().toISOString() }) }); return done(); }
    return bad("bad request");
  } catch (e) { console.log("team:", e.message); return json({ error: "try again" }, 502); }
}
