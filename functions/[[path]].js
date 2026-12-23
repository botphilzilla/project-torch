// Clean links for TORCH (Philip, Dec 21): torchcharts.com/skillet, /skillet/monster, /charts/hot-100, /hymns/...,
// /labels/..., /media/..., /creators/..., /churches/..., /events ...
// Cloudflare Pages runs this for every address that isn't a file. It looks the address up in the small route files
// that scripts/seo.py writes at deploy (site/seo/r/<xx>.json), then sends the normal TORCH page with that page's
// title, description, preview image, canonical link and schema.org data, plus the facts as plain HTML inside the page
// (so search engines and AI crawlers can read them without running the app). The app then opens the same page.
// While in beta the page keeps index.html's noindex tag, and Cloudflare Access still locks the whole site.

const BASE = "https://torchcharts.com/";
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const fmt = n => { n = +n || 0; for (const [d, s] of [[1e9, "B"], [1e6, "M"], [1e3, "K"]]) if (n >= d) return (n / d).toFixed(1).replace(/\.0$/, "") + s; return String(Math.round(n)); };
const shard = s => { let h = 0x811c9dc5; for (const b of new TextEncoder().encode(s)) { h ^= b; h = Math.imul(h, 0x01000193) >>> 0; } return (h & 0xff).toString(16).padStart(2, "0"); };
const songName = (t, a) => { const c = String(t).replace(/\s*[\(\[][^\)\]]*(official|video|lyric|audio|visuali|ao vivo|live|clipe)[^\)\]]*[\)\]]/ig, "").split(/\s+[-–|]\s+/); return (c.length > 1 && c[0].toLowerCase().includes(String(a).toLowerCase().slice(0, 4)) ? c.slice(1).join(" - ") : c[0]).trim() || t; };
/* Search results show about 60 letters of a title and 155 of a description */
const clip = (t, n) => { t = String(t || "").replace(/\s+/g, " ").trim(); if (t.length <= n) return t; const c = t.slice(0, n - 1); return c.slice(0, Math.max(c.lastIndexOf(" "), n - 30)).replace(/[\s,.;:·-]+$/, "") + "…"; };
const fit = (...opts) => opts.find(t => t.length <= 60) || clip(opts[opts.length - 1], 60);
const many = (n, one) => `${n} ${one}${n === 1 ? "" : "s"}`;
/* The same safety headers as site/_headers, which Cloudflare applies to files only, not to these pages */
const SAFE = { "x-content-type-options": "nosniff", "referrer-policy": "strict-origin-when-cross-origin", "x-frame-options": "SAMEORIGIN", "strict-transport-security": "max-age=31536000",
  "permissions-policy": "camera=(), microphone=(), geolocation=(), payment=()", "content-security-policy": "frame-ancestors 'self'; object-src 'none'; base-uri 'self'" };
const yt = id => "https://www.youtube.com/watch?v=" + id;
const thumb = id => `https://i.ytimg.com/vi/${id}/hqdefault.jpg`;
const avatar = im => !im ? BASE + "brand/og-image.png" : String(im).startsWith("dz:") ? `https://e-cdns-images.dzcdn.net/images/artist/${im.slice(3)}/500x500-000000-80-0-0.jpg` : `https://yt3.googleusercontent.com/${im}=s400-c-k-c0x00ffffff-no-rj`;
const fmtD = d => { try { return new Date(d + "T12:00:00Z").toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric", timeZone: "UTC" }); } catch (e) { return d; } };
const crumbs = list => ({ "@type": "BreadcrumbList", itemListElement: list.map(([n, u], i) => ({ "@type": "ListItem", position: i + 1, name: n, item: BASE + u })) });

async function asset(env, url, path, kind = "json") {
  const r = await env.ASSETS.fetch(new Request(new URL(path, url)));
  if (!r.ok) return null;
  return kind === "json" ? r.json().catch(() => null) : r.text();
}

function chartsLine(c) {
  return Object.entries(c || {}).map(([n, x]) => ({ n, now: x.now, pk: x.pk, wk: x.wk })).filter(x => x.pk);
}

async function songPage(env, url, en, path) {
  const p = await asset(env, url, `/artists/${en.k}.json`);
  if (!p) return null;
  const s = (p.songs || []).find(x => x.id === en.id);
  if (!s) return null;
  const ks = await asset(env, url, `/seo/k/${shard(en.k)}.json`) || {};
  const [ap, sp] = ks[en.k] || [en.k, {}];
  const nm = songName(s.t, p.a);
  const ch = chartsLine(s.c);
  const peak = ch.reduce((m, x) => Math.min(m, x.pk), 999);
  const desc = `${nm} by ${p.a}: ${fmt(s.v)} YouTube views${peak < 999 ? `, peaked at No. ${peak} on TORCH` : ""}. ${p.s || p.g} song${s.p ? ` released ${fmtD(s.p)}` : ""}. Chart history, views and where to listen on TORCH.`;
  const more = (p.songs || []).filter(x => x.id !== s.id).sort((a, b) => (b.v || 0) - (a.v || 0)).slice(0, 12);
  let b = `<article class="seo"><p><a href="/${esc(ap)}">${esc(p.a)}</a></p><h1>${esc(nm)}</h1><p>${esc(p.a)} · ${esc(p.s || p.g)}${p.c ? " · " + esc(p.c) : ""}${s.p ? " · Released " + esc(fmtD(s.p)) : ""}</p>`;
  b += `<p><b>${fmt(s.v)}</b> views on YouTube${s.w != null ? `, +${fmt(s.w)} this week` : ""}. <a href="${yt(s.id)}">Watch on YouTube</a></p>`;
  if (ch.length) b += `<h2>Charts</h2><ul>${ch.map(x => `<li>${esc(x.n)}: ${x.now ? "No. " + x.now + " now, " : ""}peak No. ${x.pk}, ${x.wk} ${x.wk === 1 ? "week" : "weeks"}</li>`).join("")}</ul>`;
  if (more.length) b += `<h2>More by ${esc(p.a)}</h2><ol>${more.map(x => `<li><a href="/${esc(ap)}/${esc(sp[x.id] || "")}">${esc(songName(x.t, p.a))}</a> · ${fmt(x.v)} views</li>`).join("")}</ol>`;
  b += `</article>`;
  const ld = { "@context": "https://schema.org", "@graph": [
    { "@type": "MusicRecording", name: nm, url: BASE + path, image: thumb(s.id), genre: p.s || p.g, ...(s.p ? { datePublished: s.p } : {}),
      byArtist: { "@type": "MusicGroup", name: p.a, url: BASE + ap }, sameAs: [yt(s.id)],
      interactionStatistic: { "@type": "InteractionCounter", interactionType: "https://schema.org/WatchAction", userInteractionCount: s.v || 0 } },
    crumbs([["TORCH", ""], [p.a, ap], [nm, path]])] };
  return { title: fit(`${nm} by ${p.a}: chart history and views`, `${nm} by ${p.a}`), desc, img: thumb(s.id), body: b, ld, route: `song-${en.k}.${en.id}`, type: "music.song" };
}

/* artists with no songs yet are packed 128 to a set in d/a/ (scripts/v2_data.py) */
const packed = k => { let h = 0x811c9dc5; for (const b of new TextEncoder().encode(k)) { h ^= b; h = Math.imul(h, 0x01000193) >>> 0; } return (h & 127).toString(16).padStart(2, "0"); };
async function artistPage(env, url, en, path) {
  const p = await asset(env, url, `/artists/${en.k}.json`) || (await asset(env, url, `/d/a/${packed(en.k)}.json`) || {})[en.k];
  if (!p) return null;
  const ks = await asset(env, url, `/seo/k/${shard(en.k)}.json`) || {};
  const sp = (ks[en.k] || [path, {}])[1];
  const songs = (p.songs || []).slice().sort((a, b) => (b.v || 0) - (a.v || 0)).slice(0, 30);
  const ch = chartsLine(p.charts).filter(x => x.now);
  const tot = p.views && p.views.length ? p.views[p.views.length - 1][1] : 0;
  const bio = p.bio || {};
  const facts = [bio.born && `Born ${bio.born}${bio.bp ? " in " + bio.bp : ""}`, bio.formed && `Formed ${bio.formed}${bio.fl ? " in " + bio.fl : ""}`, bio.died && `Died ${bio.died}`].filter(Boolean);
  const desc = `${p.a} is a ${p.s || p.g} artist${p.c ? " from " + p.c : ""} on TORCH, the Christian music charts.${tot ? ` ${fmt(tot)} total YouTube views.` : ""}${ch.length ? ` No. ${ch[0].now} on ${ch[0].n}.` : ""} Top songs, chart history and stats.`;
  let b = `<article class="seo"><h1>${esc(p.a)}</h1><p>${esc(p.s || p.g)}${p.c ? " · " + esc(p.c) : ""}${tot ? " · " + fmt(tot) + " YouTube views" : ""}</p>`;
  if (facts.length) b += `<p>${esc(facts.join(". "))}.</p>`;
  if (ch.length) b += `<h2>On the charts now</h2><ul>${ch.map(x => `<li>No. ${x.now} on ${esc(x.n)} (peak No. ${x.pk})</li>`).join("")}</ul>`;
  if (songs.length) b += `<h2>Top songs</h2><ol>${songs.map(x => `<li><a href="/${esc(path)}/${esc(sp[x.id] || "")}">${esc(songName(x.t, p.a))}</a> · ${fmt(x.v)} views</li>`).join("")}</ol>`;
  b += `</article>`;
  const so = p.so || {};
  const same = [p.ch, so.web, so.ig && "https://www.instagram.com/" + so.ig, so.x && "https://x.com/" + so.x, so.tt && "https://www.tiktok.com/@" + so.tt,
    so.fb && "https://www.facebook.com/" + so.fb, bio.wp, bio.mb && "https://musicbrainz.org/artist/" + bio.mb, bio.wd && "https://www.wikidata.org/wiki/" + bio.wd].filter(Boolean);
  const ld = { "@context": "https://schema.org", "@graph": [
    { "@type": "MusicGroup", name: p.a, url: BASE + path, image: avatar(p.im), genre: p.s || p.g, ...(p.c ? { foundingLocation: { "@type": "Place", name: p.c } } : {}),
      ...(same.length ? { sameAs: same } : {}),
      track: songs.slice(0, 10).map(x => ({ "@type": "MusicRecording", name: songName(x.t, p.a), url: BASE + path + "/" + (sp[x.id] || "") })) },
    crumbs([["TORCH", ""], [p.a, path]])] };
  return { title: `${p.a}: songs, charts and stats`, desc, img: avatar(p.im), body: b, ld, route: `artist-${en.k}`, type: "profile" };
}

async function chartPage(env, url, en, path) {
  const c = await asset(env, url, `/seo/c/${en.c}.json`);
  if (!c) return null;
  const songs = c.k === "s";
  const items = c.l.map(x => songs
    ? `<li><a href="/${esc(x[3] || x[4] || "")}">${esc(x[1])}</a> · <a href="/${esc(x[4] || "")}">${esc(x[2])}</a> · ${fmt(x[5])} views</li>`
    : `<li><a href="/${esc(x[3] || "")}">${esc(x[1])}</a> · ${esc(x[2])}${x[4] ? " · top song: " + esc(songName(x[4], x[1])) : ""}</li>`).join("");
  const top = c.l.slice(0, 3).map(x => songs ? `${x[1]} by ${x[2]}` : x[1]).join(", ");
  const desc = `${c.n.replace(/ this week$/, "")} on TORCH, updated ${fmtD(c.asof)}: ${top}${c.l.length > 3 ? " and more" : ""}. Ranked by real YouTube views.`;
  const b = `<article class="seo"><h1>${esc(c.n)}</h1><p>Updated ${esc(fmtD(c.asof))}. Ranked by YouTube views; the weekly chart closes Thursday 9 PM Central.</p><ol>${items}</ol></article>`;
  const ld = { "@context": "https://schema.org", "@graph": [
    { "@type": "ItemList", name: c.n, url: BASE + path, numberOfItems: c.l.length, itemListOrder: "https://schema.org/ItemListOrderAscending",
      itemListElement: c.l.slice(0, 100).map((x, i) => ({ "@type": "ListItem", position: x[0] || i + 1, url: BASE + (songs ? (x[3] || x[4] || "") : (x[3] || "")),
        name: songs ? `${x[1]} by ${x[2]}` : x[1] })) },
    crumbs([["TORCH", ""], ["Charts", "charts/hot-100"], [c.n, path]])] };
  return { title: c.n, desc, body: b, ld, route: c.h, type: "website" };
}

function dataPage(en, path) {
  const d = en.d || {};
  if (en.t === "h") {
    const words = (d.x || []).map(([t, s]) => `<p style="white-space:pre-line">${t === "r" ? "<em>" : ""}${esc(s)}${t === "r" ? "</em>" : ""}</p>`).join("");
    return { title: `${d.t}: hymn words and every version`, desc: `Full public-domain words of ${d.t} (${d.w}, ${d.y}) and every version on TORCH, ranked by views.`,
      body: `<article class="seo"><h1>${esc(d.t)}</h1><p>Words by ${esc(d.w)}, ${esc(d.y)}. Public domain.</p>${words}</article>`,
      ld: { "@context": "https://schema.org", "@type": "MusicComposition", name: d.t, url: BASE + path, lyricist: { "@type": "Person", name: d.w }, datePublished: String(d.y || ""),
        lyrics: { "@type": "CreativeWork", text: (d.x || []).map(x => x[1]).join("\n\n") } }, route: en.h, type: "article" };
  }
  if (en.t === "l") {
    return { title: `${d.n}: artists and chart insights`, desc: `${d.n} on TORCH: its ${many(d.arts.length, "artist")}, their songs on the Christian music charts and label insights.`,
      body: `<article class="seo"><h1>${esc(d.n)}</h1><p>Record label${d.pa ? " · part of " + esc(d.pa) : ""}</p><h2>Artists</h2><ul>${d.arts.map(([n, p]) => `<li>${p ? `<a href="/${esc(p)}">${esc(n)}</a>` : esc(n)}</li>`).join("")}</ul></article>`,
      ld: { "@context": "https://schema.org", "@type": "Organization", name: d.n, url: BASE + path, ...(d.pa ? { parentOrganization: { "@type": "Organization", name: d.pa } } : {}) }, route: en.h, type: "website" };
  }
  if (en.t === "o") {
    const kind = { creators: "Christian YouTube creator", churches: "Church" }[d.sec] || "Christian media outlet";
    let b = `<article class="seo"><h1>${esc(d.n)}</h1><p>${esc(kind)}${d.c ? " · " + esc(d.c) : ""}${d.den ? " · " + esc(d.den) : ""}</p>${d.bio ? `<p>${esc(d.bio)}</p>` : ""}`;
    if (d.addr) b += `<p>Address: ${esc(d.addr)}</p>`;
    if (d.pastor) b += `<p>Senior pastor: ${esc(d.pastor)}</p>`;
    b += `</article>`;
    const same = [d.web && "https://" + String(d.web).replace(/^https?:\/\//, ""), d.yt && "https://www.youtube.com/" + d.yt].filter(Boolean);
    return { title: fit(`${d.n}: ${kind}`, d.n), desc: (d.bio || `${d.n}, ${kind} on TORCH.`), body: b, img: d.im ? avatar(d.im) : null,
      ld: { "@context": "https://schema.org", "@type": d.sec === "churches" ? "Church" : "Organization", name: d.n, url: BASE + path, description: d.bio || "",
        ...(same.length ? { sameAs: same } : {}), ...(d.addr ? { address: d.addr } : {}) }, route: en.h, type: "profile" };
  }
  if (en.t === "m") {
    const img = BASE + (d.im || "brand/og-image.png");
    return { title: d.t, desc: d.k, img, body: `<article class="seo"><h1>${esc(d.t)}</h1><p>${esc(d.k)}</p></article>`,
      ld: { "@context": "https://schema.org", "@type": "Article", headline: d.t, description: d.k, image: img, url: BASE + path, datePublished: d.p,
        author: { "@type": "Organization", name: "TORCH" }, publisher: { "@type": "Organization", name: "TORCH", logo: BASE + "brand/icon-512.png" } }, route: en.h, type: "article" };
  }
  if (en.t === "v") {
    return { title: en.n, desc: `${en.n} on TORCH, the Christian music and media charts, updated every night.`, body: `<article class="seo"><h1>${esc(en.n)}</h1></article>`,
      ld: { "@context": "https://schema.org", "@type": "WebPage", name: en.n, url: BASE + path }, route: en.h, type: "website" };
  }
  return null;
}

function fill(shell, pg, path) {
  const canon = BASE + path;
  const title = esc(pg.title) + " | TORCH";
  pg = { ...pg, desc: clip(pg.desc, 158) };
  const img = esc(pg.img || BASE + "brand/og-image.png");
  const head = `<base href="/"><script>window.TORCH_ROUTE=${JSON.stringify(pg.route)};window.TORCH_PATH=${JSON.stringify("/" + path)};</script>`;
  const tail = pg.gone ? `<meta name="robots" content="noindex">` : `<link rel="canonical" href="${esc(canon)}"><meta property="og:url" content="${esc(canon)}"><meta name="twitter:title" content="${title}"><meta name="twitter:description" content="${esc(pg.desc)}"><meta name="twitter:image" content="${img}">` +
    `<script type="application/ld+json">${JSON.stringify(pg.ld).replace(/</g, "\\u003c")}</script>`;
  const cut = shell.indexOf("</head>");  // only the small head is searched; the big app script is left alone
  let h = shell.slice(0, cut + 7).replace(/<head>/i, "<head>" + head)
    .replace(/<title>[^<]*<\/title>/, `<title>${title}</title>`)
    .replace(/<meta name="description" content="[^"]*">/, `<meta name="description" content="${esc(pg.desc)}">`)
    .replace(/<meta property="og:title" content="[^"]*">/, `<meta property="og:title" content="${esc(pg.title)}">`)
    .replace(/<meta property="og:description" content="[^"]*">/, `<meta property="og:description" content="${esc(pg.desc)}">`)
    .replace(/<meta property="og:image" content="[^"]*">/, `<meta property="og:image" content="${img}">`)
    .replace(/<meta property="og:type" content="[^"]*">/, `<meta property="og:type" content="${esc(pg.type || "website")}">`)
    .replace(/<meta name="twitter:(title|description|image)" content="[^"]*">/g, "")
    .replace(/<meta property="og:url" content="[^"]*">/g, "").replace(/<link rel="canonical" href="[^"]*">/g, "")
    .replace(/<\/head>/i, tail + "</head>");
  let rest = shell.slice(cut + 7);
  const tag = '<section id="view">', at = rest.indexOf(tag);
  if (at >= 0) rest = rest.slice(0, at + tag.length) + pg.body + rest.slice(at + tag.length);
  return h + rest;
}

async function gone(env, url, path) {
  const shell = await asset(env, url, "/", "text");
  const pg = { title: "Page not found", desc: "This page is not on TORCH.", body: "", ld: {}, route: "notfound", gone: true };
  // the address goes into a script as is, so "<" is written as \u003c
  return new Response(shell ? fill(shell, pg, path).replace(/window\.TORCH_PATH="(?:[^"\\]|\\.)*"/, () => "window.TORCH_PATH=location.pathname") : "Page not found",
    { status: 404, headers: { ...SAFE, "content-type": "text/html; charset=utf-8", "cache-control": "no-store" } });
}

export async function onRequest(ctx) {
  const { request, env, next } = ctx;
  if (request.method !== "GET" && request.method !== "HEAD") return next();
  const url = new URL(request.url);
  if (url.hostname === "www.torchcharts.com") return Response.redirect(BASE + url.pathname.slice(1) + url.search, 301); // one address for the whole site
  let path;
  try { path = decodeURIComponent(url.pathname).replace(/^\/+|\/+$/g, ""); } catch (e) { return gone(env, url, "not-found"); } // a broken % in the address
  if (!path || /\.[a-z0-9]{1,6}$/i.test(path.split("/").pop())) {
    // Old /p/artist/<key>.html pages -> the artist's clean address
    const m = path.match(/^p\/artist\/([a-z0-9-]+)\.html$/);
    if (m) {
      const ks = await asset(env, url, `/seo/k/${shard(m[1])}.json`) || {};
      return Response.redirect(BASE + (ks[m[1]] ? ks[m[1]][0] : ""), 301);
    }
    if (path.startsWith("p/")) return Response.redirect(BASE, 301);
    return next();
  }
  if (path.startsWith("cdn-cgi/")) return next(); // Cloudflare's own addresses
  const low = path.toLowerCase();
  const rs = await asset(env, url, `/seo/r/${shard(low)}.json`);
  const en = rs && rs[low];
  if (!en) {
    // A folder like /privacy/ answers itself. Anything else doesn't exist: the TORCH "Page not found" page, with a real 404
    const r = await next();
    return r.status === 404 ? gone(env, url, path) : r;
  }
  // One address per page: lower case, no trailing slash
  if (low !== path || url.pathname.endsWith("/")) return Response.redirect(BASE + low + url.search, 301);
  let pg = null;
  try {
    pg = en.t === "s" ? await songPage(env, url, en, path) : en.t === "a" ? await artistPage(env, url, en, path)
      : en.t === "c" ? await chartPage(env, url, en, path) : dataPage(en, path);
  } catch (e) { pg = null; }
  if (!pg) return next();
  const shell = await asset(env, url, "/", "text");
  if (!shell) return next();
  return new Response(fill(shell, pg, path), { headers: { ...SAFE, "content-type": "text/html; charset=utf-8", "cache-control": "public, max-age=300" } });
}
