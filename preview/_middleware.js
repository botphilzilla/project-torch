// Lock for the private V2 preview. .github/workflows/preview.yml copies this file into functions/ for preview deploys only;
// it never ships with the live site. Without the passphrase every address, data files included, answers 401.
// Cloudflare's free plan stops a request after about 10 ms of processor time. So the slow passphrase check runs once, at
// sign-in, and turns the passphrase into a proof kept in the cookie. Every file after that needs one quick hash of the proof.
// (Dec 22: the slow check used to run for each file, about 60 ms each, so Cloudflare could drop files at random.)
// Only the salt and a hash of the proof are stored here; neither one opens the preview.
const SALT = "508d232db1f8a32ebf2008d72d395c90", CHECK = "39a60818c7eeb5fea1f3a185cd494f46269288ac31da7b6db80181fdc7d19393", COOKIE = "torch_preview";
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("");
const bytes = h => new Uint8Array(h.match(/../g).map(x => parseInt(x, 16)));
const utf = s => new TextEncoder().encode(s);
async function proof(p) { const k = await crypto.subtle.importKey("raw", utf(p), "PBKDF2", false, ["deriveBits"]); return hex(await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: bytes(SALT), iterations: 10000 }, k, 256)); }
const same = (a, b) => { let d = a.length ^ b.length; for (let i = 0; i < a.length && i < b.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i); return d === 0; };
const valid = async t => /^[0-9a-f]{64}$/.test(t) && same(hex(await crypto.subtle.digest("SHA-256", utf(t))), CHECK);
const page = bad => new Response(`<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>TORCH V2 preview</title><style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0F172A;color:#F8FAFC;font:17px/1.5 system-ui,sans-serif}form{width:min(88vw,380px)}h1{font-size:30px;margin:0 0 6px}p{color:#C3CCDA;margin:0 0 20px}input,button{box-sizing:border-box;width:100%;height:50px;border-radius:10px;font:inherit;padding:0 14px}input{border:1px solid #475569;background:#0B1222;color:#fff;margin-bottom:12px}button{border:0;background:linear-gradient(90deg,#FF3366,#FF6600,#FFB800);color:#0F172A;font-weight:700;cursor:pointer}b{color:#FF8FA8}</style><form method="post" action="/__preview"><h1>TORCH V2 preview</h1><p>${bad ? "<b>That passphrase didn't match.</b> Check it and try again." : "Private preview. Enter the passphrase to look around."}</p><input name="p" type="password" autocomplete="current-password" aria-label="Passphrase" placeholder="Passphrase" autofocus required><button>Open the Preview</button></form></html>`, { status: 401, headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store", "x-robots-tag": "noindex" } });

export async function onRequest({ request, next }) {
  const url = new URL(request.url);
  if (url.pathname === "/__preview" && request.method === "POST") {
    const f = await request.formData().catch(() => null), p = String((f && f.get("p")) || "").trim();
    const t = p.length > 200 ? "" : await proof(p);
    if (!await valid(t)) return page(true);
    return new Response(null, { status: 303, headers: { location: "/", "cache-control": "no-store", "set-cookie": `${COOKIE}=${t}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=2592000` } });
  }
  // Stripe's test messages can't type a passphrase. Those two addresses check Stripe's signature themselves.
  if (/^\/api\/(stripe-webhook|webhooks\/stripe)$/.test(url.pathname) && request.method === "POST") return next();
  const m = (request.headers.get("cookie") || "").match(/(?:^|;\s*)torch_preview=([^;]+)/);
  if (!m || !await valid(m[1])) return page(false);
  const r = await next(), o = new Response(r.body, r);
  o.headers.set("x-robots-tag", "noindex");
  // shared caches must not keep a copy that skips the lock
  o.headers.set("cache-control", (r.headers.get("cache-control") || "no-cache").replace(/public|s-maxage=\d+/g, "").replace(/^[\s,]+/, "") + ", private");
  return o;
}
