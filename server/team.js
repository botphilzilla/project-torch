// Which Team a public address belongs to, whether it is paid up, and where its embeds may run.
import { rpc } from "./members.js";
// On hold (Philip, Dec 22 2026): YouTube's rules don't allow an API built on their data. While api is false, /api/v1/* and /embed/team/*
// answer 404 and no key or website can be added. The code and tables stay. Its twin for the pages is V2.TEAM_API in site/v2/shell.js.
export const TEAM = { api: false };
export const TERMS = "Private/internal use only — no resale, redistribution, or competing chart products";
export const PAUSED = "Live data paused — update billing on torchcharts.com";
export const sha = async s => [...new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)))].map(x => x.toString(16).padStart(2, "0")).join("");
export const newKey = () => { const A = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789"; let s = ""; while (s.length < 40) for (const b of crypto.getRandomValues(new Uint8Array(48))) if (b < 224 && s.length < 40) s += A[b % 56]; return "torch_live_" + s; };
export const slugOf = s => String(s || "").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 60).replace(/-$/, "");
// "https://Agency.com/page" -> "https://agency.com". Only https sites, plus localhost for a developer trying it out.
export function origin(s) { try { const u = new URL(/^https?:\/\//i.test(s) ? s : "https://" + s); return (u.protocol === "https:" && /\.[a-z]{2,}$/i.test(u.hostname)) || (u.protocol === "http:" && /^(localhost|127\.0\.0\.1)$/.test(u.hostname)) ? u.origin : ""; } catch (e) { return ""; } }
export const artistsOf = lists => [...new Set((Array.isArray(lists) ? lists : []).flatMap(l => (l && l.l || []).filter(o => o && o.t === "a").map(o => String(o.k))))].slice(0, 100);
// The private preview (behind its passphrase) and a local test copy have a made-up Team, "demo", so the pages can be seen before anyone buys one.
export const preview = request => /^(v2-preview\.torchcharts\.pages\.dev|localhost|127\.0\.0\.1)$/.test(new URL(request.url).hostname);
const DEMO = { active: true, team: "demo", origins: [], brand: { name: "Sample Booking Co.", color: "#0F766E", foot: "Sample Booking Co. · samplebooking.example", agent: { n: "Jordan Sample", t: "Booking agent", e: "jordan@samplebooking.example", p: "" } }, lists: [{ n: "Roster", l: ["philwickham", "forrestfrank", "lecrae", "elevationworship", "brandonlake"].map(k => ({ t: "a", k })) }] };
export async function teamPage(env, request, slug) {
  if (preview(request) && slug === "demo") return DEMO;
  if (preview(request) && slug === "demo-paused") return { active: false };
  if (!/^[a-z0-9-]{3,40}$/.test(slug || "") || !env.SUPABASE_SECRET_KEY) return null;
  return await rpc(env, "team_page", { s: slug });
}
const text = (s, n) => String(s ?? "").slice(0, n);
export const cleanAgent = a => ({ n: text((a || {}).n, 80), t: text((a || {}).t, 60), e: text((a || {}).e, 120), p: text((a || {}).p, 40) });
export const cleanBrand = b => ({ name: text((b || {}).name, 60), color: /^#[0-9a-f]{6}$/i.test((b || {}).color || "") ? b.color : "#C2410C", foot: text((b || {}).foot, 90), logo: /^data:image\/(png|webp|jpeg);base64,[\w+/=]+$/.test((b || {}).logo || "") ? b.logo : "", agent: cleanAgent((b || {}).agent) });
