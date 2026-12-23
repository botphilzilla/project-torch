// My TORCH for beta testers, with no second sign-up (Philip, Dec 22: "most dont do it").
// A beta tester has already signed in to torchcharts.com through Cloudflare Access with their email. This endpoint
// checks Cloudflare's signed login token (Cf-Access-Jwt-Assertion, verified against the team's public keys, so it
// can't be faked, even on the pages.dev address), then asks Supabase for a one-time sign-in token for that same
// email, creating the account the first time. The page trades the token for a normal Supabase session (verifyOtp).
// Cloudflare Pages settings (Philip saves them himself; nothing secret is in the repo or the site code):
//   SUPABASE_SECRET_KEY  encrypted secret: Supabase's new "sb_secret_..." key (not the legacy service_role key)
//   CF_ACCESS_TEAM       plain text: the Zero Trust team domain, e.g. "yourteam.cloudflareaccess.com"
//   CF_ACCESS_AUD        optional: the Access application's AUD tag, so only this app's logins count
// Without the first two it answers 501 and the site keeps the normal email sign-in.

import { isReview, reviewer } from "../../server/review.js";
const SB_URL = "https://mdulvyiuzsvqwkppacwy.supabase.co";
const b64u = s => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/").padEnd(Math.ceil(s.length / 4) * 4, "=")), c => c.charCodeAt(0));
const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { "content-type": "application/json", "cache-control": "no-store" } });

let CERTS = null, CERTS_AT = 0;
async function verify(jwt, team, aud) {
  const [h, p, s] = String(jwt || "").split(".");
  if (!s) return null;
  const head = JSON.parse(new TextDecoder().decode(b64u(h)));
  const body = JSON.parse(new TextDecoder().decode(b64u(p)));
  if (body.iss !== "https://" + team || !(body.exp > Date.now() / 1000) || !body.email) return null;
  if (aud && ![].concat(body.aud || []).includes(aud)) return null;
  if (!CERTS || Date.now() - CERTS_AT > 36e5) {
    CERTS = (await (await fetch(`https://${team}/cdn-cgi/access/certs`)).json()).keys || [];
    CERTS_AT = Date.now();
  }
  const jwk = CERTS.find(k => k.kid === head.kid);
  if (!jwk || head.alg !== "RS256") return null;
  const key = await crypto.subtle.importKey("jwk", jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
  const ok = await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, b64u(s), new TextEncoder().encode(h + "." + p));
  return ok ? String(body.email).toLowerCase() : null;
}

export async function onRequestPost({ request, env }) {
  // review.torchcharts.com: past the password page, every reviewer gets the one sample account (server/review.js)
  if (await isReview(env, request)) { try { return json(await reviewer(env)); } catch (e) { console.log("reviewer:", e.message); return json({ error: "try again" }, 502); } }
  const SK = env.SUPABASE_SECRET_KEY, team = String(env.CF_ACCESS_TEAM || "").replace(/^https?:\/\//, "").replace(/\/.*$/, "");
  if (!SK || !team) return json({ error: "not set up" }, 501);
  let email = null;
  try { email = await verify(request.headers.get("Cf-Access-Jwt-Assertion"), team, env.CF_ACCESS_AUD); } catch (e) { email = null; }
  if (!email) return json({ error: "no beta login" }, 401);
  // New sb_secret_ keys go in the apikey header only (they aren't JWTs, so no Authorization: Bearer).
  const H = { apikey: SK, "content-type": "application/json" };
  // First visit: make the account (already confirmed, since Cloudflare checked the email). 422 = it exists.
  await fetch(SB_URL + "/auth/v1/admin/users", { method: "POST", headers: H, body: JSON.stringify({ email, email_confirm: true, user_metadata: { beta: true } }) }).catch(() => null);
  const r = await fetch(SB_URL + "/auth/v1/admin/generate_link", { method: "POST", headers: H, body: JSON.stringify({ type: "magiclink", email }) });
  const j = await r.json().catch(() => ({}));
  const th = j.hashed_token || (j.properties || {}).hashed_token;
  if (!r.ok || !th) return json({ error: "supabase " + r.status }, 502);
  return json({ email, token_hash: th });
}
