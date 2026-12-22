// TORCH Labs: which unreleased features are on for this person. The rule itself is labs_eval() in the database
// (supabase/migrations/2026_12_torch_labs.sql), which reads the membership fresh each time. Nothing the page sends is believed.
import { user, rpc, db } from "./members.js";
export const STATUS = ["experimental", "beta", "graduated", "retired"], TIER = ["torchbearer", "pro", "team"], ID = /^[a-z][a-z0-9_]{1,59}$/;
export async function flagsFor(env, request) {
  const u = await user(env, request), rows = await rpc(env, "labs_eval", { uid: u ? u.id : null, mail: u ? u.email : "" }) || [];
  const member = !!u && rows.some(r => r.unlocked && r.status !== "graduated");
  return {
    flags: Object.fromEntries(rows.map(r => [r.id, r.enabled === true])),
    gone: rows.filter(r => r.status === "retired").map(r => r.id),
    // names and descriptions of unreleased work go to members only
    list: member ? rows.filter(r => r.status === "experimental" || r.status === "beta").map(({ id, name, description, status, min_tier, unlocked, enabled }) => ({ id, name, description, status, min_tier, unlocked, enabled })) : [],
    signed: !!u
  };
}
// For a Function that belongs to an unreleased feature: if (!await flagOn(env, request, "my_feature")) return json({ error: "not found" }, 404);
export const flagOn = async (env, request, id) => { try { return (await flagsFor(env, request)).flags[id] === true; } catch (e) { return false; } };
export const isAdmin = async (env, u) => !!u && ((await db(env, `site_admins?user_id=eq.${u.id}&select=user_id`)) || []).length === 1;
