// The Unsubscribe link in every member mail. Mail apps with their own Unsubscribe button POST here and it is done at once.
// Opening the link shows one button: link scanners in mail services open every link, and must not unsubscribe people.
import { rpc } from "../../server/members.js";
import { stopOk, ABOUT } from "../../server/mail.js";
const page = (t, p, b = "", status = 200) => new Response(`<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>${t} | TORCH</title><style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0F172A;color:#F8FAFC;font:17px/1.5 system-ui,sans-serif}main{width:min(88vw,420px)}h1{font-size:28px;line-height:1.15;margin:0 0 10px}p{color:#C3CCDA;margin:0 0 22px}button,a.b{display:inline-block;font:700 16px system-ui,sans-serif;background:#FF6600;color:#0B1222;border:0;border-radius:10px;padding:14px 22px;cursor:pointer;text-decoration:none}</style><main><h1>${t}</h1><p>${p}</p>${b}</main></html>`, { status, headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store", "referrer-policy": "no-referrer", "content-security-policy": "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'" } });
export async function onRequest({ request, env }) {
  const q = new URL(request.url).searchParams, uid = q.get("u"), k = q.get("k"); if (!["GET", "POST", "HEAD"].includes(request.method)) return page("Not here", "This address only handles unsubscribing.", "", 405);
  if (!env.SUPABASE_SECRET_KEY || !await stopOk(env, uid, k, q.get("s"))) return page("This link is not complete", "Copy the whole link from the email, or change your emails on TORCH.", `<a class="b" href="/#perks">Open TORCH</a>`, 400);
  if (request.method !== "POST") return page("Stop these emails?", `You will no longer get ${ABOUT[k].stop}.`, `<form method="post"><button>Unsubscribe</button></form>`);
  try { await rpc(env, "mail_stop", { who: uid, k }); return page("You're unsubscribed", `No more ${ABOUT[k].stop.replace(/^the /, "")}. You can switch it back on any time.`, `<a class="b" href="/${ABOUT[k].manage}">Manage Emails</a>`); }
  catch (e) { return page("That did not go through", "Please try the link again in a moment.", "", 502); }
}
