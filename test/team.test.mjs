// node --test test/team.test.mjs : the Team API, live one-sheets, white-label embeds, team settings and dated follows. No network.
import test from "node:test"; import { readFileSync } from "node:fs"; import assert from "node:assert/strict";
import { onRequest as api, onRequestOptions as pre } from "../functions/api/v1/[[path]].js";
import { onRequestGet as embed } from "../functions/embed/team/[[path]].js";
import { onRequestGet as page } from "../functions/p/[[path]].js";
import { onRequest as team } from "../functions/api/team.js";
import { onRequestPost as follow } from "../functions/api/follow.js";
import { TEAM, sha, newKey, origin, slugOf } from "../server/team.js";
import { layout } from "../server/mail.js";
import { alertMail, checkRules } from "../server/alerts.js";
const SITE = "https://torchcharts.com", T = "11111111-1111-1111-1111-111111111111", KEY = "torch_live_" + "a".repeat(40);
const REC = { sm: ["Ann <b>One</b>", "", "Gospel", "Kenya", 12, 15, 9, 4, 2, 1], si: [80, 1.5, "Rising"], ts: [["vid00000001", "Ann One - Song", 40]], va: { 7: [2, 1.8] }, cv: { f: [1.2, null], s: {} }, cu: { n: 6, new: 2, st: "rising", of: 90, w: [["2026-12-21", 5, 78]] }, bp: [["vid00000001", "John 3:16"]], rk: { vid00000001: [40, 3, "Gospel"] } };
const ASSETS = { fetch: async r => { const p = new URL(r.url).pathname; return p === "/d/asof.json" ? Response.json({ asof: "2026-12-21" }) : /^\/d\/m2\/a\//.test(p) ? Response.json({ annone: REC, bob: { ...REC, sm: ["Bob", ...REC.sm.slice(1)] } }) : new Response("", { status: 404 }); } };
const E = { SUPABASE_SECRET_KEY: "k", ASSETS }, lists = [{ n: "A", l: [{ t: "a", k: "annone" }, { t: "s", k: "bob", id: "x" }] }];
const real = globalThis.fetch; let log = [];
const fake = (over = {}) => { log = []; const DB = { "rpc/team_key_use": [{ state: "ok", team: T, origins: ["https://agency.com"], max_per_min: 60, used: 3 }], team_profiles: [{ slug: "agency", allowed_origins: ["https://agency.com"] }], workspaces: [{ lists }], "rpc/team_page": { active: true, team: T, origins: ["https://agency.com"], brand: { name: "Agency", color: "#0F766E", foot: "Foot", agent: { n: "Jo", e: "jo@agency.com" } }, lists }, "rpc/team_sheet_open": [{ slug: "ann", artist_slugs: ["annone"], brand_color: "#0F766E", logo_url: "", footer_text: "Foot", agent_contact: { n: "Jo" } }], team_one_sheets: [{ slug: "ann", artist_slugs: ["annone"], brand_color: "#0F766E", footer_text: "Foot", is_active: true }], user: { id: T, email: "o@agency.com", email_confirmed_at: "x" }, "rpc/team_of": T, "rpc/team_usage": [], "rpc/member_tier": 3, team_settings: [{ brand: { name: "Agency" } }], team_api_keys: [], user_follows: [], ...over };
  globalThis.fetch = async (u, o = {}) => { u = String(u); const k = u.replace(/^.*\/(rest|auth)\/v1\//, "").split("?")[0]; log.push([k, u, o]); return new Response(JSON.stringify(DB[k] === undefined ? null : DB[k])); }; };
test("the Team API and white-label embeds are on hold: nothing answers, live one-sheet links still do", async () => {
  assert.equal(TEAM.api, false); assert.match(readFileSync(new URL("../site/v2/shell.js", import.meta.url), "utf8"), /^\s*TEAM_API: false,/m); fake();
  assert.equal((await get("roster")).status, 404); assert.equal((await get("roster", { "x-torch-demo": "1" })).status, 404); assert.equal(pre({ request: new Request(SITE) }).status, 404); assert.equal((await at(embed, "/embed/team/", "agency/roster")).status, 404); assert.equal((await at(embed, "/embed/team/", "agency/annone/badge.svg")).status, 404); assert.equal(log.length, 0);
  for (const b of [{ do: "key.new", label: "x", terms: true }, { do: "origins", origins: ["https://a.com"] }]) assert.equal((await team({ env: E, request: new Request(SITE + "/api/team", { method: "POST", headers: { authorization: "Bearer t" }, body: JSON.stringify(b) }) })).status, 404);
  assert.ok(!log.some(l => (l[2].method || "GET") !== "GET" && /team_(api_keys|profiles)/.test(l[0]))); assert.equal((await at(page, "/p/", "agency/ann")).status, 200);
});
// the rest checks the parked code with the switch on, so it still works the day it comes back
test.beforeEach(() => { if (parked) TEAM.api = true; parked = true; }); let parked = false;
test.afterEach(() => { globalThis.fetch = real; TEAM.api = false; });
const get = (path, h = {}, env = E) => api({ env, params: { path: path.split("/") }, request: new Request(`${SITE}/api/v1/${path}`, { headers: { authorization: "Bearer " + KEY, ...h } }) });
const at = (fn, base, path, h = {}, q = "") => fn({ env: E, params: { path: path.split("/") }, request: new Request(`${SITE}${base}${path}${q}`, { headers: h }) });

test("api: no key, a wrong shape and an unknown key are 401, and the key itself is never looked up in the clear", async () => {
  fake(); assert.equal((await get("roster", { authorization: "" })).status, 401); assert.equal((await get("roster", { authorization: "Bearer torch_live_x" })).status, 401); assert.equal(log.length, 0);
  assert.equal((await api({ env: E, params: { path: ["roster"] }, request: new Request(`${SITE}/api/v1/roster?key=${KEY}`) })).status, 401);
  fake({ "rpc/team_key_use": [{ state: "none" }] }); assert.equal((await get("roster")).status, 401); assert.equal(JSON.parse(log[0][2].body).h, await sha(KEY)); assert.ok(!JSON.stringify(log).includes(KEY));
});
test("api: a lapsed Team is 402 with the agreed words", async () => { fake({ "rpc/team_key_use": [{ state: "unpaid", team: T }] }); const r = await get("roster"); assert.equal(r.status, 402); assert.deepEqual(await r.json(), { error: "Team subscription inactive" }); assert.equal(log.length, 1); });
test("api: speed limit is 429 and says when to come back", async () => { fake({ "rpc/team_key_use": [{ state: "slow", team: T, origins: [], max_per_min: 60, used: 61 }] }); const r = await get("roster"); assert.equal(r.status, 429); assert.ok(+r.headers.get("retry-after") > 0); assert.equal(r.headers.get("x-ratelimit-remaining"), "0"); });
test("api: websites off the list are refused, listed ones are named in the answer, servers need no website", async () => {
  fake(); assert.equal((await get("roster", { origin: "https://evil.com" })).status, 403);
  fake(); const r = await get("roster", { origin: "https://agency.com" }); assert.equal(r.status, 200); assert.equal(r.headers.get("access-control-allow-origin"), "https://agency.com");
  fake(); const s = await get("roster"); assert.equal(s.status, 200); assert.match(s.headers.get("vary"), /authorization/); assert.equal(s.headers.get("cache-control"), "private, max-age=300"); assert.equal(s.headers.get("access-control-allow-origin"), null);
  assert.equal((await pre({ request: new Request(SITE, { method: "OPTIONS", headers: { origin: "https://a.co" } }) })).status, 204);
});
test("api: roster holds only shortlisted artists, and other artists cannot be read", async () => {
  fake(); const j = await (await get("roster")).json(); assert.deepEqual(j.artists.map(a => a.slug), ["annone"]); assert.deepEqual(j.artists[0].movement, { arrow: "up", spots: 3 });
  fake(); assert.equal((await get("artist/bob/signals")).status, 403); fake(); assert.equal((await get("artist/nobody/signals")).status, 404);
});
test("api: signals, church and one-sheet, with no view counts anywhere", async () => {
  fake(); const s = await (await get("artist/ann-one/signals")).json(); assert.equal(s.velocity_7d.index, 150); assert.equal(s.velocity_7d.days_measured, 2); assert.equal(s.velocity_30d, null); assert.deepEqual(s.genre_rank, { genre: "Gospel", rank: 2 });
  fake(); const c = await (await get("artist/annone/church")).json(); assert.equal(c.churches_30d, 6); assert.equal(c.status, "rising"); assert.equal(c.scripture_pairings[0].passage, "John 3:16");
  fake(); const o = await (await get("one-sheet/ann")).json(); assert.equal(o.url, SITE + "/p/agency/ann"); assert.equal(o.artists[0].badge_url, SITE + "/embed/team/agency/annone/badge.svg");
  assert.ok(!/view/i.test(JSON.stringify([s, c, o])));
  fake(); assert.equal((await api({ env: E, params: { path: ["roster"] }, request: new Request(SITE + "/api/v1/roster", { method: "POST" }) })).status, 405);
});
test("the sample Team answers only on the preview", async () => {
  fake({ "rpc/team_page": null }); assert.equal((await get("roster", { authorization: "", "x-torch-demo": "1" })).status, 401); assert.equal((await at(page, "/p/", "demo/annone")).status, 404); assert.match(await (await at(embed, "/embed/team/", "demo/roster")).text(), /isn&#39;t available|isn't available/);
});
test("live one-sheet: fresh numbers, names escaped, lapsed or switched off shows no data", async () => {
  fake(); const r = await at(page, "/p/", "agency/ann"), t = await r.text(); assert.equal(r.status, 200); assert.match(t, /#12/); assert.match(t, /Ann &lt;b&gt;One/); assert.ok(!t.includes("<b>One</b>")); assert.match(r.headers.get("content-security-policy"), /default-src 'none'/);
  for (const o of [{ "rpc/team_page": { active: false } }, { "rpc/team_sheet_open": [] }]) { fake(o); const p = await (await at(page, "/p/", "agency/ann")).text(); assert.match(p, /Live data paused/); assert.ok(!/Ann|#12|Agency/.test(p)); }
  fake({ "rpc/team_page": null }); assert.equal((await at(page, "/p/", "nobody/ann")).status, 404);
});
test("embeds: only on allowed websites, only shortlisted artists, a quiet card when paused", async () => {
  fake(); const r = await at(embed, "/embed/team/", "agency/annone", { referer: "https://agency.com/roster" }), t = await r.text(); assert.match(t, /Momentum/); assert.match(r.headers.get("content-security-policy"), /frame-ancestors https:\/\/torchcharts\.com https:\/\/agency\.com$/); assert.ok(!t.includes("jo@agency.com"));
  fake(); assert.match(await (await at(embed, "/embed/team/", "agency/annone", {}, "?agent=1")).text(), /jo@agency\.com/);
  fake(); const x = await (await at(embed, "/embed/team/", "agency/annone", { referer: "https://evil.com/" })).text(); assert.match(x, /switched on for this website/); assert.ok(!x.includes("Momentum"));
  fake(); assert.ok(!(await (await at(embed, "/embed/team/", "agency/bob")).text()).includes("Momentum"));
  fake({ "rpc/team_page": { active: false } }); const p = await at(embed, "/embed/team/", "agency/roster", { referer: "https://evil.com/" }); assert.equal(p.status, 200); assert.match(await p.text(), /Live data paused — update billing on/);
  fake({ "rpc/team_page": { active: false } }); const b = await at(embed, "/embed/team/", "agency/annone/badge.svg"); assert.equal(b.headers.get("content-type"), "image/svg+xml"); assert.match(await b.text(), /Paused/);
});
const act = (o, over) => { fake(over); return team({ env: E, request: new Request(SITE + "/api/team", { method: "POST", headers: { authorization: "Bearer t" }, body: JSON.stringify(o) }) }); };
test("keys: terms first, two at most, shown once, only the fingerprint saved, owner only", async () => {
  assert.equal((await act({ do: "key.new", label: "Site" })).status, 400);
  assert.equal((await act({ do: "key.new", terms: true }, { team_api_keys: [{ id: 1 }, { id: 2 }] })).status, 400);
  const r = await act({ do: "key.new", terms: true, label: "Site" }), j = await r.json(), sent = JSON.parse(log.find(l => l[0] === "team_api_keys" && l[2].method === "POST")[2].body);
  assert.match(j.key, /^torch_live_[A-Za-z0-9]{40}$/); assert.equal(sent.key_hash, await sha(j.key)); assert.ok(!JSON.stringify(sent).includes(j.key)); assert.equal(sent.key_prefix, j.key.slice(0, 15)); assert.ok(sent.terms_accepted_at); assert.deepEqual(sent.allowed_origins, ["https://agency.com"]);
  assert.ok(!log.find(l => l[0] === "team_api_keys" && !l[2].method && l[1].includes("key_hash")));
  assert.equal((await act({ do: "key.new", terms: true }, { "rpc/team_of": "22222222-2222-2222-2222-222222222222" })).status, 403);
  assert.equal((await act({ do: "address", slug: "x-y-z" }, { "rpc/team_of": null })).status, 403); assert.notEqual(newKey(), newKey());
});
test("websites and addresses are cleaned before they are saved", async () => {
  assert.equal(origin("Agency.com/roster?x=1"), "https://agency.com"); assert.equal(origin("http://agency.com"), ""); assert.equal(origin("javascript:alert(1)"), ""); assert.equal(origin("http://localhost:3000"), "http://localhost:3000"); assert.equal(slugOf("Café & Søns, Inc."), "cafe-s-ns-inc");
  assert.equal((await act({ do: "origins", origins: ["a.com", "b.com", "c.com", "d.com"] })).status, 400); assert.equal((await act({ do: "origins", origins: ["*"] })).status, 400);
  assert.equal((await act({ do: "sheet.save", artists: ["annone", "bob"] })).status, 400); assert.equal((await act({ do: "address", slug: "demo" })).status, 400);
});
test("follows: the date and rank come from TORCH, never from the page", async () => {
  fake(); await follow({ env: E, request: new Request(SITE + "/api/follow", { method: "POST", headers: { authorization: "Bearer t" }, body: JSON.stringify({ artists: ["annone", "nobody"], rank_at_follow: 1, followed_at: "2020-01-01" }) }) });
  const p = log.find(l => l[0] === "user_follows" && l[2].method === "POST"); assert.deepEqual(JSON.parse(p[2].body), [{ user_id: T, artist_slug: "annone", rank_at_follow: 12 }]); assert.match(p[2].headers.prefer, /ignore-duplicates/);
  fake({ "rpc/member_tier": 0 }); assert.equal((await follow({ env: E, request: new Request(SITE + "/api/follow", { method: "POST", headers: { authorization: "Bearer t" }, body: '{"artists":["annone"]}' }) })).status, 403);
});
test("alert rules: first look only remembers, then a crossing, a jump and new churches each send once", () => {
  const rec = r => ({ annone: { ...REC, sm: [...REC.sm.slice(0, 4), r, ...REC.sm.slice(5)] } }), R = (rule_type, threshold, last_value, x = {}) => ({ id: "1", target_type: "artist", target_id: "annone", rule_type, threshold, last_value, last_sent_at: null, ...x }), run = (r, rank) => checkRules([r], rec(rank), new Date("2026-12-22"));
  assert.equal(run(R("enters_top_50", 50, null), 40).hits.length, 0); assert.equal(run(R("enters_top_50", 50, null), 40).values["1"], 40);
  assert.equal(run(R("enters_top_50", 50, 61), 40).hits.length, 1); assert.equal(run(R("enters_top_50", 50, 45), 40).hits.length, 0);
  assert.equal(run(R("jumps_spots", 10, 30), 19).hits.length, 1); assert.equal(run(R("jumps_spots", 10, 30), 25).hits.length, 0);
  assert.equal(run(R("new_church_adds", 2, 0), 5).hits.length, 1); assert.equal(run(R("new_church_adds", 2, 0, { last_sent_at: "2026-12-20" }), 5).hits.length, 0); assert.equal(run(R("new_church_adds", 5, 0), 5).hits.length, 0);
  const s = { ...R("enters_top_50", 50, 90), target_type: "song", target_id: "annone.vid00000001" }; assert.equal(run(s, 5).hits.length, 1);
  const m = layout("alerts", alertMail([], run(R("enters_top_50", 50, 61), 40).hits), "2026-12-21", "#", ""); assert.match(m.subject, /Ann/); assert.ok(!m.html.includes("<b>One</b>"));
});
