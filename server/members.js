// Who is signed in, what they pay for, and the signed cookie that opens the member files.
// Used by functions/_middleware.js and functions/api/*. Settings are listed in docs/memberships.md.
// Without SUPABASE_SECRET_KEY and MEMBER_COOKIE_SECRET everything here says no: the live site stays on the free files.
export const SB_URL = "https://mdulvyiuzsvqwkppacwy.supabase.co";
export const COOKIE = "torch_m", HOURS = 2; // the page renews it while the member is around, so an ended membership closes within 2 hours
export const json = (o, status = 200, h = {}) => new Response(JSON.stringify(o), { status, headers: { "content-type": "application/json", "cache-control": "no-store", ...h } });
const enc = s => new TextEncoder().encode(s);
export const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("");
export async function hmac(secret, text) {
  const k = await crypto.subtle.importKey("raw", enc(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return hex(await crypto.subtle.sign("HMAC", k, enc(text)));
}
export const same = (a, b) => { let d = a.length ^ b.length; for (let i = 0; i < a.length && i < b.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i); return d === 0; };

// The pass: "tier.expires.user.signature". Nothing secret is in it, and changing any part breaks the signature.
export async function makePass(secret, tier, uid, now = Date.now()) {
  const body = `${tier}.${Math.floor(now / 1000) + HOURS * 3600}.${uid}`;
  return body + "." + await hmac(secret, body);
}
export async function readPass(secret, request, now = Date.now()) {
  const m = (request.headers.get("cookie") || "").match(new RegExp(`(?:^|;\\s*)${COOKIE}=([^;]+)`));
  if (!secret || !m) return 0;
  const i = m[1].lastIndexOf("."), body = m[1].slice(0, i), [tier, exp] = body.split(".");
  if (i < 0 || !(+exp > now / 1000) || !same(await hmac(secret, body), m[1].slice(i + 1))) return 0;
  return Math.max(0, Math.min(3, +tier || 0));
}
export const setPass = v => `${COOKIE}=${v}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=${v ? HOURS * 3600 : 0}`;

// The gate, run by functions/_middleware.js for every address. d/m1 = Torchbearer and up, d/m2 = Pro and Team.
// Only the plain spelling of a member file's address can open it; %2F, //, .. and other spellings are refused.
const PLAIN = /^\/d\/m([12])\/(?:[a-z0-9_-]+\/)*[a-z0-9_-]+\.json$/;
export function isMember(pathname) {
  let p = pathname; for (let i = 0; i < 5; i++) { let q; try { q = decodeURIComponent(p); } catch (e) { break; } if (q === p) break; p = q; }
  return /(^|\/)d\/(.*\/)?m[12](\/|$)/i.test(p.replace(/\\/g, "/").replace(/\/{2,}/g, "/"));
}
export async function guard({ request, env, next }) {
  const path = new URL(request.url).pathname; if (!isMember(path)) return next();
  const need = +(path.match(PLAIN) || [])[1]; if (!need) return json({ error: "not found" }, 404);
  // no pass: 401, sign in. A pass for a lower plan: 403.
  const has = await readPass(env.MEMBER_COOKIE_SECRET, request); if (has < need) return json({ error: has ? "membership" : "sign in", need }, has ? 403 : 401, { vary: "cookie" });
  const r = await next(), o = new Response(r.body, r);
  o.headers.set("cache-control", "private, max-age=600"); // never in a shared cache
  o.headers.set("vary", "cookie");
  return o;
}

const H = env => ({ apikey: env.SUPABASE_SECRET_KEY, "content-type": "application/json" });
export async function db(env, path, o = {}) {
  const r = await fetch(SB_URL + "/rest/v1/" + path, { ...o, headers: { ...H(env), ...(o.headers || {}) } });
  if (!r.ok) throw new Error("supabase " + r.status + " " + path.split("?")[0]);
  const t = await r.text(); return t ? JSON.parse(t) : null;
}
export const rpc = (env, fn, args) => db(env, "rpc/" + fn, { method: "POST", body: JSON.stringify(args) });
// The signed-in person behind "Authorization: Bearer <their Supabase token>", checked by Supabase itself.
export async function user(env, request) {
  const t = (request.headers.get("authorization") || "").replace(/^Bearer\s+/i, "");
  if (!t || !env.SUPABASE_SECRET_KEY) return null;
  const r = await fetch(SB_URL + "/auth/v1/user", { headers: { apikey: env.SUPABASE_SECRET_KEY, authorization: "Bearer " + t } });
  const u = r.ok ? await r.json().catch(() => null) : null;
  return u && u.id ? { id: u.id, email: u.email_confirmed_at || u.confirmed_at ? String(u.email || "").toLowerCase() : "" } : null;
}
export const tierOf = async (env, u) => +await rpc(env, "member_tier", { uid: u.id, mail: u.email }) || 0;
// The sign-in and plan check for a paid Function: const g = await need(env, request, 2); if (g instanceof Response) return g;
// g = { u, tier }. 401 without a sign-in, 403 when the plan is too low (1 Torchbearer, 2 Pro, 3 Team). The tier is read fresh each time.
export async function need(env, request, min) {
  if (!env.SUPABASE_SECRET_KEY) return json({ error: "not set up" }, 501);
  try { const u = await user(env, request); if (!u) return json({ error: "sign in" }, 401); const tier = await tierOf(env, u); return tier >= min ? { u, tier } : json({ error: "membership", need: min }, 403); }
  catch (e) { return json({ error: "try again" }, 502); }
}
