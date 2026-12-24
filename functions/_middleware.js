// Reviewer login (review.torchcharts.com) for Google's YouTube API review (Philip, Dec 23 2026).
// torchcharts.com itself stays behind Cloudflare Access (emailed code + beta NDA). Reviewers get a separate address,
// review.torchcharts.com, that is NOT in the Access application. On that address only, this page asks for one shared
// password and then shows the normal site. Nothing here changes torchcharts.com or www.
//
// The password is never in this public repo: Philip saves it in Cloudflare Pages > torchcharts > Settings >
// Variables and secrets as REVIEW_PASS (type Secret). Turn the review login off by deleting REVIEW_PASS (the address
// then answers "closed") or by removing the review.torchcharts.com custom domain. Remove this file after approval.
//
// What reviewers see (Philip, Dec 23 2026: "make sure youtube-review has access to the highest tier"): past the password, each
// request goes on to a separate build with the paid features open, on the Pages branch "review" (docs/review.md on the
// memberships branch). It only opens for requests signed here. The two sites are never mixed: when that build is
// slow to answer, the reviewer sees a short "one moment" page that tries again by itself.

const HOST = "review.torchcharts.com";
const COOKIE = "torch_review";
const DAYS = 30;
const BUILD = "https://review.torchcharts.pages.dev", SIGNED = "x-torch-review";

async function sign(secret, text) {
  const k = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const s = await crypto.subtle.sign("HMAC", k, new TextEncoder().encode(text));
  return [...new Uint8Array(s)].map(b => b.toString(16).padStart(2, "0")).join("");
}

function same(a, b) {
  if (a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
}

async function ticket(secret, until) {
  return until + "." + (await sign(secret, "review:" + until));
}

async function valid(secret, cookie) {
  const m = /(?:^|;\s*)torch_review=([0-9]+)\.([0-9a-f]{64})/.exec(cookie || "");
  if (!m || +m[1] < Date.now()) return false;
  return same(m[2], await sign(secret, "review:" + m[1]));
}

const page = (msg = "") => new Response(`<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow">
<title>TORCH reviewer sign-in</title><style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0F172A;color:#f1f5f9;font:16px/1.5 system-ui,sans-serif}
form{width:min(360px,90vw);background:#111c33;border:1px solid #24324f;border-radius:14px;padding:28px}h1{margin:0 0 6px;font-size:22px}
p{margin:0 0 18px;color:#94a3b8;font-size:14px}label{display:block;font-size:14px;margin:12px 0 6px}
input{width:100%;box-sizing:border-box;padding:11px 12px;border-radius:9px;border:1px solid #334155;background:#0b1222;color:#fff;font-size:16px}
button{margin-top:18px;width:100%;padding:12px;border:0;border-radius:9px;background:linear-gradient(90deg,#FF3366,#FF6600);color:#fff;font-weight:700;font-size:16px;cursor:pointer}
.e{color:#fca5a5;margin-top:12px;font-size:14px}</style></head><body><form method="post" action="/review-login">
<h1>TORCH</h1><p>Sign-in for app reviewers. No Google account or email is needed.</p>
<label for="u">Username</label><input id="u" name="u" autocomplete="username" value="youtube-review">
<label for="p">Password</label><input id="p" name="p" type="password" autocomplete="current-password" required autofocus>
<button type="submit">Sign in</button>${msg ? `<div class="e">${msg}</div>` : ""}</form></body></html>`,
  { status: msg ? 401 : 200, headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex, nofollow" } });

// The request as sent on to the reviewers' build. A new deploy can miss for a moment, so it tries three times.
async function build({ request, env }) {
  const url = new URL(request.url), now = Date.now(), headers = new Headers(request.headers), read = /^(GET|HEAD)$/.test(request.method);
  headers.delete("cookie"); // the password ticket stays here
  headers.set(SIGNED, now + "." + (await sign(env.SUPABASE_SECRET_KEY, "torch-review:" + now)));
  const body = read ? undefined : await request.arrayBuffer();
  let r = null;
  for (let n = 0; n < 3; n++) {
    if (n) await new Promise(k => setTimeout(k, 400 * n));
    r = await fetch(BUILD + url.pathname + url.search, { method: request.method, headers, body, redirect: "manual" }).catch(() => null);
    if (r && r.headers.get(SIGNED)) break;
    r = null; // the build never saw it (no mark on the answer), so sending it again is safe
  }
  if (!r) {
    const html = (request.headers.get("accept") || "").includes("text/html");
    return new Response(html ? '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta http-equiv="refresh" content="6"><title>TORCH</title><body style="font:16px system-ui;background:#0F172A;color:#F8FAFC;display:grid;place-items:center;min-height:90vh"><p>One moment. TORCH is updating and this page will open by itself.</p>' : '{"error":"try again"}',
      { status: 503, headers: { "content-type": html ? "text/html; charset=utf-8" : "application/json", "cache-control": "no-store", "retry-after": "6" } });
  }
  const out = new Response(r.body, r), to = out.headers.get("location");
  if (to && to.startsWith(BUILD)) out.headers.set("location", to.slice(BUILD.length) || "/");
  return out;
}

export async function onRequest(ctx) {
  const { request, env, next } = ctx;
  const url = new URL(request.url);
  // Cloudflare Access checks Pages custom domains against the project's pages.dev app too, so review.torchcharts.com
  // only opens once torchcharts.pages.dev is out of the Access app (Dec 24). The bare pages.dev address is closed here
  // instead: it always sends people to torchcharts.com, which keeps its Access beta gate.
  if (url.hostname === "torchcharts.pages.dev")
    return new Response(null, { status: 302, headers: { location: "https://torchcharts.com" + url.pathname + url.search, "cache-control": "no-store", "x-robots-tag": "noindex, nofollow" } });
  if (url.hostname !== HOST) return next();  // torchcharts.com, www and preview addresses: unchanged
  const secret = env.REVIEW_PASS;
  if (!secret) return new Response("Reviewer access is closed.", { status: 404, headers: { "x-robots-tag": "noindex, nofollow" } });

  if (url.pathname === "/review-login" && request.method === "POST") {
    const f = await request.formData().catch(() => null);
    const u = String(f?.get("u") || "").trim().toLowerCase(), p = String(f?.get("p") || "");
    if (u === "youtube-review" && same(await sign(secret, p), await sign(secret, secret))) {
      const until = Date.now() + DAYS * 864e5;
      return new Response(null, { status: 303, headers: {
        location: "/", "cache-control": "no-store",
        "set-cookie": `${COOKIE}=${await ticket(secret, until)}; Path=/; Max-Age=${DAYS * 86400}; HttpOnly; Secure; SameSite=Lax` } });
    }
    await new Promise(r => setTimeout(r, 800));  // slows guessing
    return page("That username or password isn't right.");
  }
  if (url.pathname === "/review-logout") {
    return new Response(null, { status: 303, headers: { location: "/", "set-cookie": `${COOKIE}=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Lax` } });
  }
  if (!(await valid(secret, request.headers.get("cookie")))) return page();
  const r = await build(ctx);
  const out = new Response(r.body, r);
  out.headers.set("x-robots-tag", "noindex, nofollow");
  return out;
}
