// Verse text in modern translations for the "Scripture behind this song" box: ESV (Crossway) and one API.Bible version.
//   GET /api/scripture              -> {"versions":[{"id":"esv","ab":"ESV"}]}   which ones are switched on
//   GET /api/scripture?v=esv&ref=JHN.3.16-17,PSA.23.1  -> {"p":[{"ref","text"}],"copyright","link","fums"}
//
// READ BEFORE ADDING A KEY. Both services are free for NON-COMMERCIAL sites only, checked Dec 22, 2026:
//   ESV API: "your website must be non-commercial" (api.esv.org). Its text may also not be processed by AI.
//   API.Bible Starter: no ads, revenue, paid subscriptions or in-app purchases (api.bible/terms-and-conditions).
// TORCH has a shop link and plans paid memberships, so get written permission (or a paid plan) first. Until then leave the keys
// out: this answers with an empty list, the page shows no buttons, and verses stay in the public-domain versions.
//
// Cloudflare Pages settings (secrets):  ESV_API_KEY   and   API_BIBLE_KEY + API_BIBLE_ID ("<bible id>|NIV", the version's id and short name)
// Limits kept here: ESV text is never stored (Crossway allows at most 500 stored verses), so only the reader's own browser keeps it
// for a few minutes. API.Bible answers are kept at the edge for a day (it allows 30) to stay inside 5,000 calls a month. Both are
// capped at 40 verses a request and only answer TORCH's own pages.

const BOOKS = "GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO ECC SNG ISA JER LAM EZK DAN HOS JOL AMO OBA JON MIC NAM HAB ZEP HAG ZEC MAL MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAS 1PE 2PE 1JN 2JN 3JN JUD REV".split(" ");
const ESV_COPY = "Scripture quotations marked “ESV” are from the ESV® Bible (The Holy Bible, English Standard Version®), © 2001 by Crossway, a publishing ministry of Good News Publishers. Used by permission. All rights reserved.";
const json = (o, status = 200, cache = "no-store") => new Response(JSON.stringify(o), { status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": cache } });

function parse(q) {
  const out = []; let n = 0;
  for (const s of String(q || "").split(",").slice(0, 8)) {
    const m = s.match(/^([1-3A-Z]{3})\.(\d{1,3})\.(\d{1,3})(?:-(\d{1,3}))?$/); if (!m) return null;
    const b = BOOKS.indexOf(m[1]), c = +m[2], v = +m[3], to = +(m[4] || v); if (b < 0 || !c || !v || to < v) return null;
    n += to - v + 1; out.push({ code: m[1], b, c, v, to });
  }
  return out.length && n <= 40 ? out : null;
}

const answer = r => r.ok ? r.json() : Promise.reject(r.status);
async function esv(refs, key) {
  // Book, chapter and verse as numbers (43003016 = John 3:16), so no book name can be misread
  const id = x => n => String(x.b + 1).padStart(2, "0") + String(x.c).padStart(3, "0") + String(n).padStart(3, "0");
  const q = refs.map(x => id(x)(x.v) + (x.to > x.v ? "-" + id(x)(x.to) : "")).join(",");
  const u = "https://api.esv.org/v3/passage/text/?" + new URLSearchParams({ q, "include-passage-references": "false", "include-headings": "false", "include-footnotes": "false", "include-short-copyright": "false", "include-verse-numbers": "false", "include-first-verse-numbers": "false", "indent-poetry": "false", "indent-paragraphs": "0" });
  const j = await fetch(u, { headers: { Authorization: "Token " + key }, signal: AbortSignal.timeout(8000) }).then(answer);
  if ((j.passages || []).length !== refs.length) throw 502;
  return { p: refs.map((x, i) => ({ ref: `${x.code}.${x.c}.${x.v}-${x.to}`, text: j.passages[i].replace(/\s+/g, " ").trim() })), copyright: ESV_COPY, link: "https://www.esv.org" };
}
async function apiBible(refs, key, id) {
  const got = await Promise.all(refs.map(x => fetch(`https://rest.api.bible/v1/bibles/${encodeURIComponent(id)}/passages/${x.code}.${x.c}.${x.v}-${x.code}.${x.c}.${x.to}?` + new URLSearchParams({ "content-type": "text", "include-titles": "false", "include-verse-numbers": "false", "include-notes": "false" }), { headers: { "api-key": key }, signal: AbortSignal.timeout(8000) }).then(answer)));
  return { p: refs.map((x, i) => ({ ref: `${x.code}.${x.c}.${x.v}-${x.to}`, text: String(got[i].data.content || "").replace(/\s+/g, " ").trim() })), copyright: String((got[0].data || {}).copyright || "").trim(), link: "https://api.bible", fums: got.map(g => (g.meta || {}).fumsToken).filter(Boolean) };
}

export async function onRequestGet({ request, env, waitUntil }) {
  const url = new URL(request.url), site = request.headers.get("Sec-Fetch-Site");
  if (site && site !== "same-origin") return json({ error: "TORCH pages only" }, 403);
  const [bid, ab] = String(env.API_BIBLE_ID || "").split("|").map(s => s.trim());
  const on = [env.ESV_API_KEY && { id: "esv", ab: "ESV" }, env.API_BIBLE_KEY && bid && { id: "ab", ab: ab || "Bible" }].filter(Boolean);
  const v = url.searchParams.get("v");
  if (!v) return json({ versions: on }, 200, "public, max-age=600");
  if (!on.some(x => x.id === v)) return json({ error: "not set up" }, 404);
  const refs = parse(url.searchParams.get("ref")); if (!refs) return json({ error: "bad reference" }, 400);
  try {
    if (v === "esv") return json(await esv(refs, env.ESV_API_KEY), 200, "private, max-age=600");
    const k = new Request(new URL("/api/scripture?" + new URLSearchParams({ v, b: bid, ref: refs.map(x => `${x.code}.${x.c}.${x.v}-${x.to}`).join(",") }), url)), hit = await caches.default.match(k);
    if (hit) return hit;
    const r = json(await apiBible(refs, env.API_BIBLE_KEY, bid), 200, "public, max-age=86400");
    waitUntil(caches.default.put(k, r.clone())); return r;
  } catch (e) { return json({ error: "The Bible service did not answer" }, e === 429 ? 429 : 502); }
}
