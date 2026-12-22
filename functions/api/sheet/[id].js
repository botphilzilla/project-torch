// GET a shared one-sheet and count the opening (a number only: no address, no cookie, nothing about the visitor).
// sheet_open() answers nothing once the owner's membership has ended, and the page then shows the free sheet.
import { json, rpc } from "../../../server/members.js";
const pack = k => { let h = 0x811c9dc5; for (const b of new TextEncoder().encode(k)) { h ^= b; h = Math.imul(h, 0x01000193) >>> 0; } return (h & 127).toString(16).padStart(2, "0"); };
export async function onRequestGet({ request, env, params }) {
  if (!env.SUPABASE_SECRET_KEY) return json({ error: "not set up" }, 501);
  if (!/^[a-z0-9]{12}$/.test(params.id || "")) return json({ error: "not found" }, 404);
  try {
    const r = (await rpc(env, "sheet_open", { sid: params.id }) || [])[0]; if (!r) return json({ error: "not found" }, 404);
    const more = async k => { const f = await env.ASSETS.fetch(new URL(`/d/m2/a/${pack(k)}.json`, request.url)); return f.ok ? (await f.json())[k] || {} : {}; };
    const ks = r.key.split(","), x = r.kind === "tour" ? Object.fromEntries(await Promise.all(ks.map(async k => [k, await more(k)]))) : await more(ks[0]);
    return json({ kind: r.kind, key: r.key, o: r.o, b: r.b, x });
  } catch (e) { return json({ error: "try again" }, 502); }
}
