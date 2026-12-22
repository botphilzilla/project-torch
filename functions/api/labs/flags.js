// GET /api/labs/flags -> { flags: { id: true|false }, gone: [retired ids], list: [for members] }
// A visitor, a free account and a canceled member get false for everything that isn't graduated.
import { json } from "../../../server/members.js";
import { flagsFor } from "../../../server/labs.js";
export async function onRequestGet({ request, env }) {
  if (!env.SUPABASE_SECRET_KEY) return json({ flags: {}, gone: [], list: [], signed: false });
  try { const { signed, ...r } = await flagsFor(env, request); return json(r, 200, signed ? { vary: "authorization" } : { "cache-control": "public, max-age=60", vary: "authorization" }); }
  catch (e) { return json({ error: "try again" }, 502); }
}
