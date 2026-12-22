// POST { kind: "onesheet" | "tour", key, o, b } from a Pro or Team member -> { id } for a short link.
import { json, user, tierOf, db } from "../../../server/members.js";
const cut = (s, n) => String(s ?? "").slice(0, n);
export async function onRequestPost({ request, env }) {
  if (!env.SUPABASE_SECRET_KEY) return json({ error: "not set up" }, 501);
  const raw = await request.text(); if (raw.length > 400000) return json({ error: "too big" }, 413);
  let q; try { q = JSON.parse(raw); } catch (e) { return json({ error: "bad request" }, 400); }
  const kind = q.kind === "tour" ? "tour" : "onesheet", keys = String(q.key || "").split(","), b = q.b || null;
  if (keys.length > 5 || (kind === "onesheet" && keys.length > 1) || keys.some(k => !/^[^\s~,/]{1,80}$/.test(k))) return json({ error: "bad request" }, 400);
  try {
    const u = await user(env, request); if (!u) return json({ error: "sign in" }, 401);
    const t = await tierOf(env, u); if (t < (kind === "tour" ? 3 : 2)) return json({ error: "membership" }, 402);
    const o = Object.fromEntries(Object.entries(q.o || {}).slice(0, 12).map(([k, v]) => [cut(k, 12), Array.isArray(v) ? v.slice(0, 20).map(x => cut(x, 20)) : cut(v, 600)]));
    const brand = t > 2 && b ? { name: cut(b.name, 60), color: cut(b.color, 7), foot: cut(b.foot, 90), logo: /^data:image\/(png|webp|jpeg);base64,/.test(b.logo || "") ? cut(b.logo, 300000) : "", agent: { n: cut((b.agent || {}).n, 80), t: cut((b.agent || {}).t, 60), e: cut((b.agent || {}).e, 120), p: cut((b.agent || {}).p, 40) } } : null;
    const id = [...crypto.getRandomValues(new Uint8Array(12))].map(x => "abcdefghijkmnpqrstuvwxyz23456789"[x & 31]).join("");
    await db(env, "onesheets", { method: "POST", headers: { prefer: "return=minimal" }, body: JSON.stringify({ id, owner: u.id, kind, key: keys.join(","), title: cut(q.o && q.o.t || keys.join(", "), 80), o, b: brand }) });
    return json({ id });
  } catch (e) { return json({ error: "try again" }, 502); }
}
