// POST with the signed-in person's Supabase token: answers their tier and sets the pass that opens the member files.
import { json, user, tierOf, makePass, setPass } from "../../server/members.js";
export async function onRequestPost({ request, env }) {
  if (!env.SUPABASE_SECRET_KEY || !env.MEMBER_COOKIE_SECRET) return json({ error: "not set up" }, 501);
  try {
    const u = await user(env, request); if (!u) return json({ tier: 0 }, 401, { "set-cookie": setPass("") });
    const tier = await tierOf(env, u);
    return json({ tier }, 200, { "set-cookie": setPass(tier ? await makePass(env.MEMBER_COOKIE_SECRET, tier, u.id) : "") });
  } catch (e) { return json({ error: "try again" }, 502); }
}
export const onRequestDelete = () => json({ tier: 0 }, 200, { "set-cookie": setPass("") }); // sign out
