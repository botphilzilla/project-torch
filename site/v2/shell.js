/* TORCH V2 shell: chart pages, Cmd+K search, Quick-Peek, watchlist, Explore sheet, page routing for the V2 pages.
   Loaded on every page, so it stays small. Everything heavier is its own file in v2/, fetched when it is used:
   V2.LAZY maps a page to its file. The page's own code (index.html) shares its helpers through window.TX. */
(() => {
const LS = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d } catch (_) { return d } };
const save = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)) } catch (_) {} };
const ga = (n, o) => { try { gtag('event', n, o) } catch (_) {} };
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const X = () => window.TX, e = s => TX.esc(s);
const ic = {
  star: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M12 3l2.7 5.8 6.3.8-4.6 4.3 1.2 6.3L12 17.1 6.4 20.2l1.200-6.3L3 9.6l6.300-.8z"/></svg>',
  share: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M12 15V3m0 0L8 7m4-4 4 4M5 12v8h14v-8"/></svg>',
  find: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="m21 21-4-4"/></svg>',
  filt: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M4 6h16M7 12h10M10 18h4"/></svg>',
  grid: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z"/></svg>'
};

const V2 = window.V2 = {
  views: {}, ic, $, $$, LS, save, ga,
  /* page -> file. A file exports {render, needs?}. */
  LAZY: { compare: 'compare', radar: 'radar', workspace: 'workspace', pro: 'pro', magazine: 'magazine', story: 'magazine', archive: 'archive', watchlist: 'watchlist',
    why: 'why', pew: 'pew', smap: 'smap', countdown: 'countdown', degrees: 'degrees', first: 'first', onesheet: 'onesheet', tour: 'tour', birthday: 'birthday', perks: 'perks', podcasts: 'podcasts', credits: 'credits', labs: 'labs', studio: 'studio' },
  LISTS: ['compare', 'workspace'], // these also need every artist's name (people.json)
  load(name) { return V2._m = V2._m || {}, V2._m[name] || (V2._m[name] = import('./' + name + '.js?v=' + window.V2V).catch(() => new Promise(k => setTimeout(k, 600)).then(() => import('./' + name + '.js?v=' + window.V2V + '&again=1'))).then(m => m.default).catch(x => { delete V2._m[name]; throw x })) },

  /* ---- Membership: 0 Free, 1 Torchbearer, 2 Pro, 3 Team. Preview hosts: a switch on this device. Live: what /api/entitle answered
     for the signed-in member (v2/members.js), 0 until then. The page only decides what to draw. The member files in d/m1 and d/m2 are
     guarded by Cloudflare itself (functions/_middleware.js). NEED says which tier opens what; the words live in v2/gate.js. Paying never changes a rank. ---- */
  SALE: false, // the go-live switch: true shows prices, checkout and member sign-in on the live site (steps in docs/memberships.md)
  TEAM_API: false, // Team API and white-label embeds, on hold: YouTube's rules don't allow an API built on their data (Philip, Dec 22 2026). To bring them back, set this and TEAM.api in server/team.js to true. Live one-sheet links stay on
  STUDIO: false, // Songwriter Studio, parked for a future update (Philip, Dec 22 2026). true brings back all of it: page, menu, plans wording and, through scripts/studio_data.py, the endpoints
  preview: /\.torchcharts\.pages\.dev$|^localhost$|^127\.|^\[::1\]/.test(location.hostname),
  REVIEW: location.hostname === 'review.torchcharts.com', // the YouTube reviewers' address (docs/review.md): one sample account on the Team plan, everything open, nothing for sale
  get live() { return !V2.preview && (V2.SALE || V2.REVIEW) }, // memberships come from the signed-in account, not from this device
  get origin() { return V2.preview || V2.REVIEW ? location.origin : 'https://torchcharts.com' }, // where shared links point
  TIERS: ['Free', 'Torchbearer', 'Pro', 'Team'],
  NEED: { radar: 1, countdown: 1, compare: 1, deep: 1, deep1000: 2, birthday: 1, labs: 1, first: 1, perks: 1, drop: 1, radar50: 2, countdown50: 2, compare4: 2, why: 2, insights: 2, workspace: 2, onesheet: 2, pew: 2, smap: 2, procards: 2, credits: 2, rules: 2, studio: 2, pro: 2, team: 3, api: 3 },
  TRIAL: 7, // free days of Pro for a first membership; functions/api/checkout.js is what grants them
  sell: () => V2.preview || V2.live,
  tier: () => { if (!V2.preview) return V2.ent || 0; const v = localStorage.getItem('torch-tier'); return v == null ? localStorage.getItem('torch-pro-preview') === '1' ? 2 : 0 : Math.max(0, Math.min(3, +v || 0)) },
  fan: () => V2.tier() >= 1, pro: () => V2.tier() >= 2, team: () => V2.tier() >= 3,
  adfree: () => V2.fan(), // sponsor modules and promoted spots step aside for members
  /* a data file in the cut this member may have: d/ free, d/m1/ Torchbearer, d/m2/ Pro and Team. A refusal falls back to the free cut. */
  cut(n, fan) { const t = V2.tier(), d = t >= 2 ? 'm2/' : t === 1 && fan ? 'm1/' : ''; return (d ? V2.paid(d + n + '.json') : TX.jget('d/' + n + '.json')).catch(x => { if (d) return TX.jget('d/' + n + '.json'); throw x }) },
  paid: f => TX.jget('d/' + f).catch(async x => { if (!V2.live || !V2.tier() || !await V2.load('members').then(m => m.renew())) throw x; return TX.jget('d/' + f) }),
  extra: k => V2.paid('m2/a/' + TX.hex2(TX.fnv(k) & 127) + '.json').then(j => j[k] || {}).catch(() => ({})),
  setTier(n) { try { localStorage.setItem('torch-tier', n) } catch (_) {} torchLabs.reset(); ga('tier_preview', { tier: V2.TIERS[n] }); V2.topbar(); V2.dress(); TX.render() },
  /* profile theme and badge frames for members: v2/perks.js, only fetched for them */
  dress() { if (V2.fan() || document.documentElement.dataset.fan) V2.load('perks').then(m => m.dress()).catch(() => {}) },
  /* At most one membership prompt per page: the first caller gets it, everyone else gets nothing. */
  prompt(what, line) { const n = V2.NEED[what] || 2; if (V2.tier() >= n || V2._pr) return ''; V2._pr = 1; if (!V2.sell()) return '<p class="v2s" style="margin:16px 0 0">The full list comes with TORCH memberships, which open soon.</p>'; return `<aside class="v2teaser${n === 1 ? ' fan' : ''}"><p>${line}</p><button class="v2btn ${n === 1 ? 'p' : 'gold'} sm" type="button" data-lock="${e(what)}" data-track="${e(TX.st.v)}_${n === 1 ? 'torchbearer' : n === 3 ? 'team' : 'pro'}_prompt">See What ${V2.TIERS[n]} Adds</button></aside>` },
  lock: k => V2.load('gate').then(m => m.open(k)),

  /* ---- small pieces every page uses ---- */
  spark(sp, w = 88, h = 26) { if (!sp || sp.length < 2) return `<svg class="spk" width="${w}" height="${h}" aria-hidden="true"></svg>`; const n = sp.length - 1, P = sp.map((v, i) => [(3 + i * (w - 6) / n).toFixed(1), (h - 3 - v / 99 * (h - 6)).toFixed(1)]); return `<svg class="spk" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" role="img" aria-label="Trend: ${sp[n] >= sp[n - 1] ? 'rising' : 'easing'}"><path d="M${P.map(p => p.join(' ')).join('L')}"/><circle cx="${P[n][0]}" cy="${P[n][1]}" r="2.6"/></svg>` },
  delta(x, r = x.r) { if (x.lw == null) return `<span class="dl n">${x.wk > 1 ? 'RE' : 'NEW'}</span>`; const d = x.lw - r; return d > 0 ? `<span class="dl g" title="Up ${d}">▲ +${d}</span>` : d < 0 ? `<span class="dl b" title="Down ${-d}">▼ ${d}</span>` : '<span class="dl" title="No change">＝</span>' },
  key: o => [o.t, o.k, o.id || ''].join('|'),
  star(o) { const on = V2.watched(o); return `<button class="ib st" type="button" aria-pressed="${on}" aria-label="${on ? 'Remove from' : 'Add to'} watchlist: ${e(o.n)}" title="Watchlist" data-star="${e(JSON.stringify(o))}" data-track="${e(TX.st.v)}_watchlist_toggle">${ic.star}</button>` },
  watch: () => LS('torch-watch', []),
  watched(o) { const k = V2.key(o); return V2.watch().some(x => V2.key(x) === k) },
  toggle(o) { if (V2.live && V2.fan() && o.t !== 's' && !V2.watched(o)) V2.load('members').then(m => m.follow([o.k])).catch(() => {}); let L = V2.watch(); const k = V2.key(o), on = !L.some(x => V2.key(x) === k); L = on ? [{ ...o, d: new Date().toISOString().slice(0, 10), at: Date.now() }, ...L].slice(0, 300) : L.filter(x => V2.key(x) !== k); save('torch-watch', L); V2.topbar();
    $$('[data-star]').forEach(b => { const y = JSON.parse(b.dataset.star); if (V2.key(y) === k) b.setAttribute('aria-pressed', on) });
    V2.toast(on ? `${e(o.n)} is on your watchlist${o.r ? `, saved at #${o.r}` : ''}. <a href="#watchlist">Open</a>` : `${e(o.n)} removed.`); return on },
  seen(o) { save('torch-recent', [o, ...LS('torch-recent', []).filter(x => V2.key(x) !== V2.key(o))].slice(0, 24)) },
  recent: () => LS('torch-recent', []),
  href: o => o.t === 'a' ? '#artist-' + encodeURIComponent(o.k) : '#song-' + encodeURIComponent(o.k) + '.' + encodeURIComponent(o.id),
  img: o => o.t === 'a' ? TX.avatar(o.k, o.n, ' av') : TX.thumb({ a: o.a || o.n, id: o.id }),
  /* one card for an artist or a song, used in every rail */
  tile: (o, sub, tr) => `<a href="${V2.href(o)}" data-track="${tr || 'rail_open'}">${V2.img(o)}<b>${e(o.n)}</b><small>${e(sub || o.a || o.g || '')}</small></a>`,
  rail: (title, l, more, tr) => l.length ? `<section class="v2sec"><div class="v2sh"><h2 class="v2h2">${title}</h2>${more || ''}</div><div class="rail">${l.map(x => V2.tile(x, x.sub, tr)).join('')}</div></section>` : '',
  O: x => x.id ? { t: 's', k: x.k, id: x.id, n: TX.songName(x), a: x.a, g: x.g, r: x.r } : { t: 'a', k: x.k, n: x.a, g: x.g, r: x.r },
  day: () => { const D = TX.D, P = D.hp === 'week' ? D : D.periods[D.hp]; return { s: P.songs.All || [], a: P.artists.All || [] } },
  dayDate: () => (TX.D.pers && TX.D.pers.day || TX.D).asof,
  movers(kind = 's', n = 8) { return V2.day()[kind].map((x, i) => ({ ...x, r: i + 1 })).filter(x => x.lw && x.lw > x.r).sort((a, b) => (b.lw - b.r) / b.lw - (a.lw - a.r) / a.lw).slice(0, n) },
  /* The way on, at the bottom of every page: what's moving, what you looked at, one surprise. */
  onward(skip) { const m = V2.movers('s', 8).map(x => ({ ...V2.O(x), sub: `▲ ${x.lw - x.r} to #${x.r}` })), r = V2.recent().filter(x => !skip || V2.key(x) !== skip).slice(0, 8);
    return `<div class="v2 v2end" id="v2on">${V2.rail('Biggest movers today', m, '<a href="#songs" data-track="onward_chart_open">Open the Chart →</a>', 'onward_mover_open')}${r.length > 1 ? V2.rail('Recently viewed', r, '', 'onward_recent_open') : ''}<p style="margin:28px 0 0"><button class="v2btn" type="button" data-surprise data-track="onward_surprise_open">Surprise Me</button></p></div>` },
  surprise() { const a = V2.day().a, x = a[Math.floor(Math.random() * a.length)]; if (x) location.hash = 'artist-' + x.k },
  toast(h) { let t = $('#v2toast'); if (!t) { t = document.createElement('div'); t.id = 'v2toast'; t.setAttribute('role', 'status'); document.body.append(t) } t.innerHTML = h; t.hidden = false; clearTimeout(V2._tt); V2._tt = setTimeout(() => t.hidden = true, 3800) },
  empty: (t, p, btn) => `<div class="v2empty"><h2 class="v2h2">${t}</h2><p class="v2p">${p}</p>${btn || ''}</div>`,
  /* native <dialog>: focus stays inside, Esc closes, focus goes back where it was */
  dialog(cls, html, label) { const o = $('#v2dlg'); if (o) o.close(); const d = document.createElement('dialog'); d.id = 'v2dlg'; d.className = 'v2d ' + cls; d.setAttribute('aria-label', label || ''); d.innerHTML = (cls === 'spot' ? '' : '<button class="x" type="button" aria-label="Close">✕</button>') + html; document.body.append(d);
    d.addEventListener('close', () => d.remove()); d.addEventListener('click', ev => { if (ev.target === d || ev.target.closest('.x')) d.close() }); d.showModal(); return d },
  closeAll() { const d = $('#v2dlg'); if (d) d.close() },
  seo(o) { const s = (q, v) => { const m = $(q); if (m && v) m.setAttribute('content', v) }; if (o.t) { TX.T(o.t); s('meta[property="og:title"]', o.t + ' | TORCH'); s('meta[name="twitter:title"]', o.t + ' | TORCH') } if (o.d) { s('meta[name="description"]', o.d); s('meta[property="og:description"]', o.d); s('meta[name="twitter:description"]', o.d) } if (o.img) { s('meta[property="og:image"]', o.img); s('meta[name="twitter:image"]', o.img) };
    let j = $('#v2ld'); if (o.ld) { if (!j) { j = document.createElement('script'); j.type = 'application/ld+json'; j.id = 'v2ld'; document.head.append(j) } j.textContent = JSON.stringify({ '@context': 'https://schema.org', ...o.ld }) } else if (j) j.remove() },

  /* ---- routing ---- */
  enter() { V2._pr = 0; V2.closeAll(); const t = $('#v2toast'); if (t) t.hidden = true },
  route(h) { const st = TX.st, go = (v, a = '') => { st.v = v; st.arg = a; return true };
    if (['magazine', 'watchlist', 'archive', 'radar', 'workspace', 'pro', 'first', 'pew', 'why', 'countdown', 'birthday', 'perks', 'podcasts', 'credits', 'labs', 'notfound'].includes(h)) return go(h); if (V2.STUDIO && h === 'studio') return go(h);
    if (h === 'insights') return go('pulse'); if (h === 'scripture-map') return go('smap');
    for (const [p, v] of [['story-', 'story'], ['workspace-', 'workspace'], ['why-', 'why'], ['onesheet-', 'onesheet'], ['tour-', 'tour'], ['birthday-', 'birthday'], ['degrees-', 'degrees'], ['scripture-map-', 'smap'], ['podcasts-', 'podcasts'], ['labs-', 'labs'], ...(V2.STUDIO ? [['studio-', 'studio']] : [])]) if (h.startsWith(p)) return go(v, decodeURIComponent(h.slice(p.length)));
    if (h === 'degrees') return go('degrees'); return false },
  needs(v) { return V2.LISTS.includes(v) ? ['people', 'av'].filter(n => !TX.haveX(n)).map(n => TX.loadX(n)) : v === 'songs' || v === 'artists' ? (TX.haveC(TX.st.p, TX.st.r, TX.st.g) ? [] : [TX.loadC(TX.st.p, TX.st.r, TX.st.g)]) : [] },
  boot() { if (V2.STUDIO) document.documentElement.classList.add('studio'); else delete V2.LAZY.studio; for (const v in V2.LAZY) V2.views[v] = () => lazyView(v); V2.views.songs = () => chart('songs'); V2.views.artists = () => chart('artists'); V2.views.notfound = notfound; V2.views.pulse = insights;
    document.documentElement.style.setProperty('--topH', (($('.top') || {}).offsetHeight || 66) + 'px'); 
    if (V2.REVIEW) { document.documentElement.classList.add('sell'); V2.ent = 3; V2.load('review').then(m => m.start()).catch(() => {}) }
    else if (V2.live) { document.documentElement.classList.add('sell'); const c = LS('torch-member', null); V2.ent = c && Date.now() - c.at < 432e5 ? c.t : 0; let on = !!c || /[?&]member=[12]/.test(location.search); try { on = on || Object.keys(localStorage).some(k => /^sb-.*-auth-token$/.test(k)) } catch (_) {} if (on) setTimeout(() => V2.load('members').then(m => m.check()).catch(() => {}), 1500) }
    V2.topbar(); V2.dress();
    if (V2.preview) { const go = () => V2.load('preview').then(m => { m.start(); if (/[?&]member=[12]/.test(location.search)) V2.load('members').then(x => x.check()).catch(() => {}) }).catch(() => {}); document.readyState === 'complete' ? go() : addEventListener('load', go) } },
  topbar() { const n = V2.watch().length; $$('.v2wn').forEach(b => { b.hidden = !n; b.textContent = n > 99 ? '99+' : n }); const g = $('#v2gopro'); if (g) g.hidden = false; if (g) g.textContent = !V2.sell() ? 'Plans' : V2.pro() ? V2.TIERS[V2.tier()] + ' is on' : V2.fan() ? 'Torchbearer' : 'Go Pro' },

  /* ---- hooks the older pages call after they draw ---- */
  home: () => V2.load('home').then(m => m.render()).catch(() => {}),
  artist: p => { V2.seen({ t: 'a', k: p.k, n: p.a, g: p.g }); V2._page.artist(p) },
  song: (p, x, where) => { V2.seen({ t: 's', k: x.k, id: x.id, n: TX.songName(x), a: x.a, g: x.g }); V2._page.song(p, x, where) },
  explore, search: q => V2.load('search').then(m => m.open(q)), peek: o => V2.load('peek').then(m => m.open(o)), card: (o, k) => V2.load('card').then(m => m.open(o, k))
};

function lazyView(v) { const q = ++V2._q || (V2._q = 1); TX.view.innerHTML = TX.skel(); const tok = V2._tok = {}; V2.load(V2.LAZY[v]).then(m => { if (tok === V2._tok && TX.st.v === v) return m.render(TX.view, TX.st.arg, v) }).catch(x => { console.error(x); if (TX.st.v === v) TX.view.innerHTML = '<div class="v2">' + V2.empty('This page did not load', 'The connection dropped before the page arrived. Try it again.', '<button class="v2btn p" type="button" onclick="TX.render()">Try Again</button>') + V2.onward() + '</div>' }) }
function insights() { const tok = V2._tok = {}; if (location.hash.startsWith('#symbols')) { TX.view.innerHTML = '<div id="v2pulse"></div>'; return TX.pulse() } TX.view.innerHTML = '<div id="v2ins">' + TX.skel() + '</div><div id="v2pulse"></div>'; V2.load('insights').then(m => { if (tok === V2._tok && TX.st.v === 'pulse') m.render($('#v2ins')) }).catch(() => {}).then(() => { if (tok === V2._tok && TX.st.v === 'pulse' && $('#v2pulse')) TX.pulse() }) }
function notfound() { TX.view.innerHTML = `<div class="v2"><p class="v2e">Page not found</p><h1 class="v2h" style="margin:10px 0 14px">This one never charted.</h1><p class="v2p">The link is old or has a typo in it. Search for what you wanted, or pick up from today's biggest movers.</p><p style="margin:20px 0 0;display:flex;gap:10px;flex-wrap:wrap"><button class="v2btn p" type="button" data-search data-track="notfound_search_open">Search TORCH</button><a class="v2btn" href="#songs" data-track="notfound_chart_open">Open the Hot 100</a></p></div>` + V2.onward() }

/* ------------------------------------------------------------ chart pages ------------------------------------------------------------ */
let CS = { q: '', sort: 'rank' };
function chart(kind) {
  const st = TX.st, D = TX.D, song = kind === 'songs', live = TX.GW(), raw = TX.filt(TX.LS(kind)), top = (st.s === 'All' ? raw.slice(0, 100) : raw).map((x, i) => ({ ...x, r: i + 1 })),
    dk = [st.p, st.r, st.g, kind].join('|'), dp = V2.fan() && st.s === 'All' && V2._deep && V2._deep.key === dk ? V2._deep.l : [], all = dp.length ? top.concat(dp) : top; /* past #100: v2/deep.js */
  const place = st.r === 'World' ? '' : TX.RN(st.r) + ' ', lane = st.s !== 'All' ? st.s : st.g !== 'All' ? st.g : '', per = st.p === 'day' ? 'Daily' : st.p === 'month' ? 'Monthly' : live ? 'Weekly' : 'All-Time';
  const title = `${per} ${place}${lane ? lane + (song ? ' Hot 50' : ' Artists') : song ? 'Hot 100' : 'Top Artists'}`, days = (D.periods[st.p] || {}).asof || D.asof;
  const lbl = song ? 'songs' : 'artists', key = [st.p, st.r, st.g, st.s, kind].join('|'); if (CS.key !== key) CS = { q: '', sort: 'rank', key };
  const grid = localStorage.getItem('torch-layout') === 'grid';
  let l = all; if (CS.q) { const f = TX.fold(CS.q); l = l.filter(x => TX.fold((x.t || '') + ' ' + x.a).includes(f)) }
  if (CS.sort === 'climb') l = [...l].sort((a, b) => ((b.lw || 0) && b.lw - b.r) - ((a.lw || 0) && a.lw - a.r)); else if (CS.sort === 'new') l = song ? [...l].sort((a, b) => b.p < a.p ? -1 : 1) : [...l].filter(x => x.lw == null).concat(l.filter(x => x.lw != null)); else if (CS.sort === 'az') l = [...l].sort((a, b) => (song ? TX.songName(a) : a.a).localeCompare(song ? TX.songName(b) : b.a));
  const nf = (st.g !== 'All') + (st.r !== 'World') + (st.s !== 'All');
  const gain = live && top.filter(x => x.lw && x.lw > x.r).sort((a, b) => (b.lw - b.r) - (a.lw - a.r))[0], debut = live && top.find(x => x.lw == null && !(x.wk > 1));
  const sp = (k, x, s) => x ? `<a href="${V2.href(V2.O(x))}" data-track="chart_spotlight_${k}">${song ? TX.thumb(x) : TX.avatar(x.k, x.a, ' big')}<span style="min-width:0"><span class="v2k0">${s}</span><b>${e(song ? TX.songName(x) : x.a)}</b><small>${song ? e(x.a) : e(x.g || '')}</small></span></a>` : '';
  const spot = all.length > 4 ? `<div class="cspot">${sp('no1', all[0], 'No. 1')}${sp('gainer', gain, gain ? `Biggest gainer <span class="dl g">▲ +${gain.lw - gain.r}</span>` : '')}${sp('debut', debut, debut ? `Highest debut <span class="dl n">#${debut.r}</span>` : '')}</div>` : '';
  TX.view.innerHTML = `<div class="v2 cpage"><div class="chead"><div><h1 class="v2h">${e(title)}</h1><p class="v2s" style="margin:9px 0 0">${live ? 'Ranked by YouTube views gained ' + ({ day: 'since yesterday', month: 'over the last 30 days', week: 'this week' })[st.p] : song ? 'Ranked by average daily views since release' : 'Ranked by total views across all their songs'}. Updated ${e(TX.fmtD(days))}.</p></div></div>
  <div class="cbar" role="toolbar" aria-label="Chart filters"><button class="cp2" type="button" data-filters aria-haspopup="dialog" data-track="chart_filters_open">${ic.filt}Filters${nf ? ` <span class="mono">${nf}</span>` : ''}</button><div class="scr">
  <button class="cp2" type="button" data-sw="${song ? 'artists' : 'songs'}" data-track="chart_kind_switch">${song ? 'Songs' : 'Artists'} ⇄</button>${pers().map(([k, t, ok]) => ok ? `<button class="cp2" type="button" aria-pressed="${st.p === k}" data-p="${k}" data-track="chart_period_${k}">${t}</button>` : '').join('')}${st.g !== 'All' ? `<button class="cp2" type="button" data-clr="g" aria-label="Clear genre ${e(st.g)}">${e(st.s !== 'All' ? st.s : st.g)} ✕</button>` : ''}${st.r !== 'World' ? `<button class="cp2" type="button" data-clr="r" aria-label="Clear country ${e(TX.RN(st.r))}">${TX.FL[st.r] || ''} ${e(TX.RN(st.r))} ✕</button>` : ''}${D.genres.filter(g => g !== 'All' && g !== st.g && TX.hasG(g)).slice(0, 7).map(g => `<button class="cp2" type="button" data-g="${e(g)}" data-track="chart_genre_pick">${e(g)}</button>`).join('')}</div>
  <input class="cfind" type="search" placeholder="Find on this chart" aria-label="Find on this chart" value="${e(CS.q)}"><select class="csel" aria-label="Sort">${[['rank', 'Rank'], ['climb', 'Biggest climb'], ['new', song ? 'Newest' : 'New entries'], ['az', 'A to Z']].map(([k, t]) => `<option value="${k}"${CS.sort === k ? ' selected' : ''}>${t}</option>`).join('')}</select><button class="cp2 lay" type="button" data-layout aria-pressed="${grid}" aria-label="Grid view" data-track="chart_layout_toggle">${ic.grid}</button></div>
  ${spot}<div id="clist">${body(l, song, grid, live)}</div><div id="cdeep"></div><div id="cfoot">${TX.chBtns(kind, title, top)}<p class="v2s">Every position comes from public YouTube views, counted the same way for everyone. <a href="#symbols">Chart records</a> · <a href="#countries">All countries and languages</a>${st.r !== 'World' ? ` · <a href="#${st.r.startsWith('lang:') ? 'language-' + encodeURIComponent(st.r.slice(5)) : 'country-' + encodeURIComponent(st.r)}">${e(TX.RN(st.r))} insights</a>` : ''}</p></div></div>` + V2.onward();
  if (top.length === 100 && st.s === 'All' && !CS.q && st.n >= (dp.length || 100)) V2.load('deep').then(m => m.mount($('#cdeep'), { kind, key: dk })).catch(() => {});
  const redo = () => { chart(kind) }, f = $('.cfind'); let tm;
  f.oninput = () => { clearTimeout(tm); tm = setTimeout(() => { CS.q = f.value; const p = f.selectionStart; redo(); const n = $('.cfind'); n.focus(); n.setSelectionRange(p, p) }, 90) };
  $('.csel').onchange = ev => { CS.sort = ev.target.value; redo() };
  $('[data-layout]').onclick = () => { try { localStorage.setItem('torch-layout', grid ? 'list' : 'grid') } catch (_) {} redo() };
  $$('[data-clr]').forEach(b => b.onclick = () => { if (b.dataset.clr === 'g') { st.g = 'All'; st.s = 'All' } else st.r = 'World'; st.n = 50; TX.render() });
  $('[data-sw]').onclick = () => location.hash = song ? 'artists' : 'songs'; $('[data-filters]').onclick = () => filters(kind);
  V2.seo({ t: title + (song ? ': top Christian songs' : ''), d: `${title}, updated ${TX.fmtD(days)}. No. 1: ${all[0] ? (song ? TX.songName(all[0]) + ' by ' : '') + all[0].a : ''}. Ranked by real YouTube views.`, ld: { '@type': 'ItemList', name: 'TORCH ' + title, numberOfItems: Math.min(50, all.length), itemListElement: all.slice(0, 50).map(x => ({ '@type': 'ListItem', position: x.r, name: song ? TX.songName(x) + ' – ' + x.a : x.a, url: 'https://torchcharts.com/' + V2.href(V2.O(x)) })) } });
}
const pers = () => { const D = TX.D, P = D.periods; return [['day', 'Daily', !!P.day], ['week', TX.AT() ? 'All-Time' : 'Weekly', true], ['month', 'Monthly', !!P.month]] };
function body(l, song, grid, live) {
  const st = TX.st; if (!l.length) return V2.empty(CS.q ? 'No match on this chart' : 'Nothing in this lane yet', CS.q ? `Nothing here matches “${e(CS.q)}”. Search all of TORCH instead.` : 'No charting entries for this mix of filters. Widen the country or pick another genre.', CS.q ? `<button class="v2btn p" type="button" data-search="${e(CS.q)}">Search All of TORCH</button>` : '<button class="v2btn p" type="button" onclick="TX.st.g=\'All\';TX.st.s=\'All\';TX.st.r=\'World\';TX.render()">Clear Filters</button>');
  const val = x => song ? [live ? '+' + TX.fmt(x.w) : TX.fmt(x.v), live ? TX.PW() : 'views'] : [(live ? '+' : '') + TX.hxBig(x.sc), live ? TX.PW() : 'views'];
  const pk = x => live && x.pk ? (x.pk === x.r ? 'PEAK #' + x.pk : 'Peak #' + x.pk) + ' · ' + x.wk + (st.p === 'day' ? 'd' : 'w') : '';
  const step = st.n < 250 ? 50 : Math.min(250, l.length - st.n), more = l.length > st.n ? `<p style="text-align:center;margin:22px 0"><button class="v2btn" id="more" type="button" data-n="${step}" data-track="chart_more_load">Show ${step} More</button></p>` : '';
  if (grid) return `<ol class="cgrid2">${l.slice(0, st.n).map(x => { const o = V2.O(x); return `<li class="cg" onclick="" data-peek="${e(JSON.stringify(o))}">${song ? TX.thumb(x) : TX.avatar(x.k, x.a, ' big')}${V2.star(o)}<div class="in"><b>${x.r}</b><div style="min-width:0"><a href="${V2.href(o)}">${e(o.n)}</a><small>${song ? e(x.a) : e(x.g)} ${live && (x.r <= 100 || x.lw) ? V2.delta(x) : ''}</small></div></div></li>` }).join('')}</ol>${more}`;
  return `<ol class="clist">${l.slice(0, st.n).map(x => { const o = V2.O(x), v = val(x); return `${x.r === 101 && CS.sort === 'rank' && !CS.q ? `<li class="cbub"><b>The TORCH 1000</b> from #101</li>` : ''}<li class="cr${x.r <= 3 && CS.sort === 'rank' ? ' t3' : ''}" onclick="" data-peek="${e(JSON.stringify(o))}"><div class="no"><b>${x.r}</b>${live && (x.r <= 100 || x.lw) ? V2.delta(x) : ''}</div>${song ? TX.thumb(x) : TX.avatar(x.k, x.a, ' av')}<div class="t"><a href="${V2.href(o)}">${e(o.n)}</a><p>${song ? `<a href="#artist-${e(x.k)}">${e(x.a)}</a>${TX.FT(x)} · ` : ''}<a href="#genre-${encodeURIComponent(x.g)}">${e(x.s || x.g)}</a>${song ? TX.pc(x) : x.top ? ' · ' + e(TX.songName({ t: x.top, a: x.a })) : ''}</p></div><div class="sp">${V2.spark(x.sp)}</div><div class="v"><b>${v[0]}</b><small>${pk(x) || v[1]}</small></div><div class="ac">${V2.star(o)}<button class="ib pk0" type="button" aria-label="Share ${e(o.n)}" title="Share rank card" data-card="${e(JSON.stringify(o))}" data-track="chart_share_open">${ic.share}</button></div></li>` }).join('')}</ol>${more}`
}
/* all the filters, in one drawer (side on desktop, bottom on a phone) */
function filters(kind) {
  const st = TX.st, D = TX.D, d = V2.dialog('drawer', '', 'Chart filters');
  const draw = () => { const subs = st.g === 'All' ? [] : (D.subs[st.g] || []).filter(s => TX.LS(kind).some(x => x.s === s)), b = (a, v, on, t, off) => `<button class="cp2" type="button" data-f="${a}" data-v="${e(v)}" aria-pressed="${on}"${off ? ' disabled' : ''}>${t}</button>`;
    d.innerHTML = `<button class="x" type="button" aria-label="Close">✕</button><div class="v2pad"><h2 class="v2h2">Filters</h2>
    <div class="fgrp"><h4>Period</h4><div>${pers().map(([k, t, ok]) => b('p', k, st.p === k, t + (ok ? '' : ' · soon'), !ok)).join('')}${TX.AT() ? b('p', 'wk', false, 'Weekly · soon', 1) : ''}</div></div>
    <div class="fgrp"><h4>Genre</h4><div>${D.genres.filter(g => g === 'All' || TX.hasG(g)).map(g => b('g', g, st.g === g, g === 'All' ? 'All genres' : e(g))).join('')}</div></div>
    ${subs.length ? `<div class="fgrp"><h4>Style</h4><div>${['All', ...subs].map(s => b('s', s, st.s === s, e(s))).join('')}</div></div>` : ''}
    <div class="fgrp"><h4>Country</h4><div>${['World', ...D.regions].map(r => b('r', r, st.r === r, (r === 'World' ? '' : TX.FL[r] || '') + ' ' + e(TX.RN(r)))).join('')}</div></div>
    <div class="fgrp"><h4>Language</h4><div>${D.langs.map(l => b('r', 'lang:' + l, st.r === 'lang:' + l, e(l))).join('')}</div></div>
    <div class="fgrp"><h4>Sort</h4><div>${[['rank', 'Rank'], ['climb', 'Biggest climb'], ['new', 'Newest'], ['az', 'A to Z']].map(([k, t]) => b('sort', k, CS.sort === k, t)).join('')}</div></div>
    <div class="fgrp"><h4>View</h4><div>${b('lay', 'list', localStorage.getItem('torch-layout') !== 'grid', 'List')}${b('lay', 'grid', localStorage.getItem('torch-layout') === 'grid', 'Grid')}</div></div>
    <div class="fgrp"><h4>Source</h4><div>${b('x', '', true, 'YouTube')}${b('x', '', false, 'Apple Music · not active yet', 1)}${b('x', '', false, 'Spotify · not active yet', 1)}</div></div></div>
    <div class="fft"><button class="v2btn" type="button" data-f="reset">Reset</button><button class="v2btn p" type="button" data-f="done">Show Chart</button></div>`;
    $$('[data-f]', d).forEach(x => x.onclick = ev => { ev.stopPropagation(); const a = x.dataset.f, v = x.dataset.v, y = d.scrollTop; if (a === 'done') return d.close(); if (a === 'x') return;
      if (a === 'reset') { st.g = st.s = 'All'; st.r = 'World'; CS.sort = 'rank' } else if (a === 'sort') CS.sort = v; else if (a === 'lay') { try { localStorage.setItem('torch-layout', v) } catch (_) {} } else { st[a] = v; if (a === 'g') st.s = 'All'; if (a === 'r') { st.s = 'All'; if (st.g !== 'All' && !TX.hasG(st.g)) st.g = 'All' } }
      st.n = 50; const srt = CS.sort; (V2.needs(kind)[0] || Promise.resolve()).then(() => { CS = { q: '', sort: srt, key: [st.p, st.r, st.g, st.s, kind].join('|') }; TX.render(); if (d.open) { draw(); d.scrollTop = y } }) }) }; draw(); }

/* ------------------------------------------------------------ Explore sheet (phones) ------------------------------------------------------------ */
function explore() {
  const G = [['Charts', [['songs', 'Hot 100', 'chart'], ['artists', 'Artists', 'mic'], ['rising', 'Rising', 'trend'], ['new', 'New', 'spark'], ['videos', 'Videos', 'play'], ['directory', 'Directory', 'dir'], ['buzz', 'Buzz', 'flame'], ['shorts', 'Shorts', 'phone'], ['countries', 'Countries', 'globe']]], ['Faith', [['bible', 'Bible', 'book'], ['scripture-map', 'Scripture Map', 'book'], ['churches', 'Churches', 'church'], ['churchsongs', 'Sung in Church', 'note'], ['pew', 'Pew to Playlist', 'trend'], ['hymns', 'Hymns', 'note']]], ['Media and more', [['news', 'News', 'news'], ['podcasts', 'Podcasts', 'mic'], ['creators', 'Creators', 'cam'], ['events', 'Events', 'ticket'], ['awards', 'Awards', 'medal'], ['labels', 'Labels', 'disc'], ['producers', 'Producers', 'sliders'], ['games', 'Games', 'game'], ['degrees', 'Six Degrees', 'vs']]], ['Pro Lab', [['insights', 'Insights', 'pulse'], ['compare', 'Compare', 'vs'], ['radar', 'Radar', 'radar'], ['countdown', 'Countdown', 'flame'], ['workspace', 'Workspace', 'folder'], ...(V2.STUDIO && V2.sell() ? [['studio', 'Songwriter Studio', 'note']] : []), ['pro', 'TORCH Pro', 'spark']]]];
  const a = TX.AD && TX.AD.items[Math.floor(Date.now() / 864e5) % TX.AD.items.length], n = V2.watch().length;
  const d = V2.dialog('sheet', `<div class="v2pad"><h2 class="v2h2" style="margin-bottom:16px">Explore everything</h2><a class="exlead" href="#magazine" data-track="explore_magazine_open"><span><span class="v2e"><b>TORCH Magazine</b></span><span class="v2h3" style="display:block;margin-top:6px">Stories the numbers tell</span></span><span aria-hidden="true">→</span></a>
  <div class="exg"><a href="#watchlist" data-track="explore_watchlist_open">${TX.sbIco('star')}Watchlist${n ? ' · ' + n : ''}</a><a href="#feed" data-track="explore_mytorch_open">${TX.sbIco('bell')}My TORCH</a><a href="#first" data-track="explore_first_open">${TX.sbIco('medal')}I Was Here First</a>${V2.sell() ? `<a href="#birthday" data-track="explore_birthday_open">${TX.sbIco('spark')}Birthday Week</a>` : ''}${localStorage.getItem('torch-survey-done') ? '' : `<a href="beta/" data-track="explore_survey_open">${TX.sbIco('news')}Beta Survey</a>`}</div>
  ${G.map(([t, l]) => `<h3 class="v2k0">${t}</h3><div class="exg${t === 'Pro Lab' ? ' pro' : ''}">${l.map(([h, n, i]) => `<a href="#${h}" data-track="explore_${h.replace(/\W/g, '')}_open">${TX.sbIco(i)}${n}</a>`).join('')}</div>`).join('')}
  ${a ? `<h3 class="v2k0" style="margin-bottom:8px">The Archive Drop</h3><a class="exdrop" href="#archive" data-track="explore_archive_open"><img src="${TX.hxImg(a.img, 160)}" alt="" loading="lazy" width="72" height="72"><span style="min-width:0"><b>${e(a.t)}</b><br><small class="v2s">$${a.p} · Size ${e(a.sz || '')} · Feu de Dieu sponsors TORCH</small></span></a>` : ''}</div>`, 'Explore everything');
  $$('a', d).forEach(x => x.addEventListener('click', () => d.close()));
}

/* ------------------------------------------------------------ artist and song pages ------------------------------------------------------------ */
V2._page = {
  artist(p) {
    const v = TX.view, h = $('.ahead', v); if (!h) return; const z = p.v2 || {}, im = p.im || TX.D.av[p.k], ch = Object.entries(p.charts || {}), o = { t: 'a', k: p.k, n: p.a, g: p.g, r: z.dr || 0 };
    const best = Math.min(...ch.map(([, c]) => c.pk), 9999), hot = Object.values(Object.fromEntries((p.songs || []).filter(s => s.dr).map(s => [s.id, s.dr]))), box = document.createElement('div');
    box.className = 'ah2'; if (im) box.style.setProperty('--img', `url("${TX.AVU(im, 240)}")`); h.replaceWith(box); box.append(h); const sl = box.nextElementSibling; if (sl && sl.classList.contains('slinks')) box.append(sl);
    box.insertAdjacentHTML('beforeend', `<div class="akp">${[[z.dr && '#' + z.dr, 'on the Daily artist chart'], [best < 9999 && '#' + best, 'best chart peak'], [z.sc != null && z.sc, 'TORCH Score, out of 100'], [hot.length && '#' + Math.min(...hot), 'best song on the Daily chart'], [z.m && z.m.toFixed(2) + '×', 'momentum'], [(p.songs || []).length, 'songs tracked']].filter(x => x[0] || x[0] === 0 && x[1] === 'songs tracked').slice(0, 4).map(x => `<div><b>${x[0]}</b><small>${x[1]}</small></div>`).join('')}</div>`);
    const fb = $('.fbw', box); if (fb) fb.insertAdjacentHTML('beforeend', `${V2.star(o)}<button class="v2btn sm" type="button" data-card="${e(JSON.stringify(o))}" data-track="artist_rankcard_share">Share Rank Card</button><a class="v2btn sm" href="#onesheet-${e(p.k)}" data-track="artist_onesheet_open">One-Sheet</a>`);
    const top = (p.songs || [])[0], top2 = (p.songs || []).slice().sort((a, b) => (a.dr || 9e3) - (b.dr || 9e3) || b.v - a.v)[0] || top;
    const mo = z.m ? (z.m >= 1 ? `<b class="v2n" style="font-size:30px;color:var(--good)">${z.m.toFixed(2)}×</b>` : `<b class="v2n" style="font-size:30px">${z.m.toFixed(2)}×</b>`) : '<b class="v2n" style="font-size:30px">–</b>';
    box.insertAdjacentHTML('afterend', `<div class="v2" style="padding:0"><div class="amom">${top2 ? `<div class="v2card" style="padding:0;overflow:hidden">${TX.ytLite(top2.id, top2.t)}<div style="padding:13px 16px"><p class="v2k0" style="margin:0 0 5px">Watch now</p><a class="v2h3" style="text-decoration:none" href="#song-${e(p.k)}.${e(top2.id)}">${e(TX.songName({ ...top2, a: p.a }))}</a></div></div>` : ''}<div style="display:grid;gap:12px;align-content:start"><div class="v2card"><p class="v2k0" style="margin:0 0 10px">Momentum</p><div style="display:flex;justify-content:space-between;align-items:center;gap:14px">${mo}${V2.spark(z.sp, 130, 44)}</div><p class="v2s" style="margin:10px 0 0">${z.m ? `Today's audience against the last few days, same videos only.` : 'Needs a few more days of steady views to measure.'} ${z.st ? `Stage: <b>${z.st}</b>.` : ''}</p></div>
    <div class="v2card" id="v2why" style="min-height:104px">${(p.why || []).length ? `<p class="v2k0" style="margin:0 0 8px">Why it moved <span style="text-transform:none;letter-spacing:0">(possible)</span></p><p style="margin:0 0 10px;font-weight:600">${e(p.why[0].x)}</p><a href="#why-${e(p.k)}" data-track="artist_why_open" style="font-weight:700;font-size:14px">${p.whyn > 1 ? `See all ${p.whyn} possible reasons →` : 'How this works →'}</a>` : `<p class="v2k0" style="margin:0 0 8px">Why it moved</p><p class="v2s" style="margin:0">Nothing stands out this week: no new release, show or headline we can point to.</p>`}</div></div></div>
    ${(p.near || []).length ? `<div class="v2card" style="margin-top:12px"><div class="v2sh" style="margin:0 0 6px"><p class="v2k0" style="margin:0">Closing in on a milestone</p><a href="#countdown" style="padding:0" data-track="artist_countdown_open">All countdowns →</a></div>${p.near.slice(0, 2).map(m => `<p style="margin:9px 0 5px;display:flex;justify-content:space-between;gap:12px"><a style="min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--tx1);font-weight:600;text-decoration:none" href="#song-${e(m.k)}.${e(m.i)}">${e(TX.songName({ t: m.t, a: m.a }))}</a><span class="v2n" style="flex:none">${big(m.m)} · ${eta(m.e)}</span></p><div class="v2bar"><i style="width:${m.p}%"></i></div>`).join('')}</div>` : ''}${slots(p)}</div>`);
    if (V2.pro()) V2.load('deep').then(m => m.ranks(p)).catch(() => {});
    procards({ kind: 'artist', p }, ($('.amom', v) || box).closest('.v2') || box, 'afterend');
    const f = $('#afal', v); if (f) { const s = $('h3', f); if (s) s.textContent = 'Fans also explore' }
    v.insertAdjacentHTML('beforeend', V2.onward(V2.key(o)));
    V2.seo({ t: p.a + (p.g ? ': ' + p.g + ' charts, songs and momentum' : ''), d: `${p.a} on TORCH: ${z.dr ? '#' + z.dr + ' on the Daily artist chart, ' : ''}${p.songs.length} songs tracked, chart history, awards, shows and videos.`, img: im ? TX.AVU(im, 500) : '', ld: { '@type': 'MusicGroup', name: p.a, genre: p.g, url: 'https://torchcharts.com/#artist-' + p.k, ...(im ? { image: TX.AVU(im, 500) } : {}), ...(p.ch ? { sameAs: [p.ch] } : {}) } })
  },
  song(p, x, where) { const v = TX.view, o = { t: 's', k: x.k, id: x.id, n: TX.songName(x), a: x.a, g: x.g, r: x.dr || 0 }, a = $('.acts', v), m = ((p && p.near) || []).find(y => y.i === x.id);
    if (a) a.insertAdjacentHTML('beforeend', `${V2.star(o)}<button class="v2btn sm" type="button" data-card="${e(JSON.stringify(o))}" data-track="song_rankcard_share">Rank Card</button>${m ? `<button class="v2btn sm" type="button" data-mile="${e(JSON.stringify(m))}" data-track="song_countdown_share">${big(m.m)} in ${eta(m.e)}</button>` : ''}`);
    if (V2.fan()) V2.load('perks').then(m => m.song()).catch(() => {});
    procards({ kind: 'song', p, id: x.id, x }, $('#sglyr', v), 'beforebegin');
    v.insertAdjacentHTML('beforeend', V2.onward(V2.key(o)));
    V2.seo({ t: o.n + ' by ' + x.a, d: `${o.n} by ${x.a} on TORCH${x.dr ? ': #' + x.dr + ' on the Daily chart' : ''}. Watch, see where it charts and the verses behind it.`, img: `https://i.ytimg.com/vi/${x.id}/hqdefault.jpg`, ld: { '@type': 'MusicRecording', name: o.n, byArtist: { '@type': 'MusicGroup', name: x.a }, url: 'https://torchcharts.com/' + V2.href(o) } }) }
};
/* TORCH Labs helper. Wrap anything unreleased: if (torchLabs.isEnabled('my_flag')) { ... }
   The answer comes from the server (GET /api/labs/flags), which reads the membership itself; until it arrives, and whenever it fails,
   everything is off. The first question asks the server and draws the page again if something turned out to be on.
   In an async page, `await torchLabs.ready()` first and there is no second draw. Before memberships launch nothing is asked or shown. */
const LB = { d: null, p: null, asked: false };
window.torchLabs = {
  ready() { if (!V2.sell()) return Promise.resolve(false); return LB.p || (LB.p = V2.load('labs').then(m => m.flags()).then(d => { LB.d = d; return true }).catch(() => { LB.p = null; return false })) },
  isEnabled(id) { if (LB.d) return LB.d.flags[id] === true; if (!LB.asked && V2.sell()) { LB.asked = true; torchLabs.ready().then(ok => { LB.asked = false; if (ok && Object.values(LB.d.flags).some(Boolean)) TX.render() }) } return false },
  gone: id => !!LB.d && LB.d.gone.includes(id), // retired: leave no trace of it, not even a teaser
  list: () => LB.d ? LB.d.list : [], reset() { LB.d = LB.p = null },
  /* the LABS PREVIEW pill for a corner of the feature. Nothing once it graduates or the member dismisses it. */
  pill(id) { return torchLabs.isEnabled(id) && torchLabs.list().some(f => f.id === id) && !LS('torch-labs-pill', []).includes(id) ? `<span class="lbp"><button type="button" data-lbp="${id}" data-track="labs_pill_open">LABS PREVIEW</button><button type="button" data-lbx="${id}" aria-label="Hide this label">✕</button></span>` : '' }
};

/* the three Pro cards (v2/procards.js), once for every artist, song and album page */
const procards = (o, at, where) => { if (at && (V2.pro() || V2.sell())) V2.load('procards').then(m => m.mount(o, at, where)).catch(() => {}) };
V2.album = (p, ids) => { const t = $('.trk', TX.view); if (p && ids.length) procards({ kind: 'album', p, ids }, t, 'afterend') };
/* Slots for numbers that arrive after launch. scripts/v2_data.py copies data/social_stats.json and data/airplay.json into the
   artist files; with no data the slots are not there at all. Compare reads the same two fields.
   socials: {asof, src, rows:[{n,h,u,f,g,e}]}  f followers, g growth % over 30 days, e engagement %
   airplay: {asof, src, spins, aud, rank, fmt, st:[station, ...], tr:[spins per week, ...]} */
const slots = V2.slots = p => { const s = p.socials, a = p.airplay, B = TX.hxBig; let h = '';
  if (s && (s.rows || []).length) h += `<div class="v2card"><p class="v2k0" style="margin:0 0 10px">Social reach</p>${s.rows.map(r => `<p style="margin:0 0 8px;display:flex;justify-content:space-between;gap:12px"><a href="${e(r.u || '#')}" target="_blank" rel="noopener">${e(r.n)}${r.h ? ' @' + e(r.h) : ''}</a><span class="v2n">${B(r.f)}${r.g != null ? ` <span class="dl ${r.g >= 0 ? 'g' : 'b'}">${r.g >= 0 ? '▲ +' : '▼ '}${r.g}%</span>` : ''}</span></p>`).join('')}<p class="v2s" style="margin:0">${e(s.src || '')}${s.asof ? ', ' + e(TX.fmtD(s.asof)) : ''}</p></div>`;
  if (a && (a.spins || a.rank)) h += `<div class="v2card"><p class="v2k0" style="margin:0 0 10px">Radio airplay</p><p style="margin:0 0 8px;display:flex;justify-content:space-between;align-items:center;gap:12px"><b class="v2n" style="font-size:24px">${a.rank ? '#' + a.rank : B(a.spins)}</b>${a.tr ? V2.spark(a.tr.map(v => v / Math.max(...a.tr, 1) * 99)) : ''}</p><p class="v2s" style="margin:0">${[a.rank && a.fmt ? e(a.fmt) + ' format' : '', a.spins ? B(a.spins) + ' spins this week' : '', a.aud ? B(a.aud) + ' listeners reached' : ''].filter(Boolean).join(' · ')}${(a.st || []).length ? '<br>Top stations: ' + a.st.slice(0, 4).map(e).join(', ') : ''}<br>${e(a.src || '')}${a.asof ? ', ' + e(TX.fmtD(a.asof)) : ''}</p></div>`;
  return h ? `<div class="v2grid" style="margin-top:12px" id="v2slots">${h}</div>` : '' };
const big = V2.big = m => m >= 1e9 ? m / 1e9 + 'B' : m >= 1e6 ? m / 1e6 + 'M' : m / 1e3 + 'K';
const eta = V2.eta = d => d < 1 / 24 ? 'under an hour' : d < 1 ? (Math.round(d * 24) || 1) + (Math.round(d * 24) > 1 ? ' hours' : ' hour') : d < 1.5 ? '1 day' : Math.round(d) + ' days';

/* ------------------------------------------------------------ clicks and keys ------------------------------------------------------------ */
document.addEventListener('click', ev => { const t = ev.target.closest ? ev.target : null; if (!t || !window.TX || !TX.D) return;
  const q = s => t.closest(s); let b;
  if (b = q('[data-star]')) { ev.preventDefault(); ev.stopPropagation(); V2.toggle(JSON.parse(b.dataset.star)); return }
  if (b = q('[data-lbp]')) { V2.load('labs').then(m => m.menu(b.dataset.lbp)); return }
  if (b = q('[data-lbx]')) { save('torch-labs-pill', [...LS('torch-labs-pill', []), b.dataset.lbx]); b.closest('.lbp').remove(); return }
  if (b = q('[data-card]')) { ev.preventDefault(); V2.card(JSON.parse(b.dataset.card)); return }
  if (b = q('[data-mile]')) { ev.preventDefault(); V2.card(JSON.parse(b.dataset.mile), 'mile'); return }
  if (b = q('[data-lock]')) { ev.preventDefault(); V2.lock(b.dataset.lock); return }
  if (b = q('[data-search]')) { ev.preventDefault(); V2.search(b.dataset.search); return }
  if (q('[data-surprise]')) { V2.surprise(); return }
  if (q('#gs') && !matchMedia('(max-width:1099px)').matches) { ev.preventDefault(); $('#gq').blur(); V2.search($('#gq').value); return }
  if (q('a,button,input,select,textarea,label,iframe,summary,video')) return;
  if (b = q('[data-peek]')) { V2.peek(JSON.parse(b.dataset.peek)); return }
  if (b = q('.row')) { const a = $('a.ti[href^="#song-"],a.ti[href^="#artist-"]', b); if (a) { const h = decodeURIComponent(a.getAttribute('href').slice(1)), nm = a.textContent.trim(), m = h.match(/^song-(.+)\.([\w-]{6,})$/); V2.peek(m ? { t: 's', k: m[1], id: m[2], n: nm, a: (($('.by a[href^="#artist-"]', b) || {}).textContent || '') } : { t: 'a', k: h.slice(7), n: nm }) } }
}, true);
document.addEventListener('focusin', ev => { if (ev.target.id === 'gq' && window.TX && TX.D && !$('#v2dlg') && !matchMedia('(max-width:1099px)').matches && !V2._gf) { V2._gf = 1; setTimeout(() => V2._gf = 0, 400); ev.target.blur(); V2.search(ev.target.value) } });
document.addEventListener('keydown', ev => { if (!window.TX || !TX.D) return; const ty = /^(INPUT|TEXTAREA|SELECT)$/.test(ev.target.tagName) || ev.target.isContentEditable; if ((ev.key === 'k' && (ev.metaKey || ev.ctrlKey)) || (ev.key === '/' && !ty && !ev.metaKey && !ev.ctrlKey)) { ev.preventDefault(); V2.search() } });
/* the search box's list is ready before it is needed, without slowing the first paint */
addEventListener('pointerover', ev => { if (ev.target.closest && ev.target.closest('#gs,#tsearch,[data-search]')) V2.load('search').then(m => m.warm()) }, { passive: true });
window.V2OK();
})();
