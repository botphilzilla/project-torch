/* Facts from free music databases on artist and song pages: Wikipedia bio, 30-second Deezer previews, MusicBrainz credits.
   One small file per group of artists (scripts/music_pack.py -> d/md/<n>.json). A missing file or field shows nothing. */
const e = s => TX.esc(s), C = {};
const pack = k => { const n = TX.fnv(k) % 128; return (C[n] = C[n] || TX.jget('d/md/' + n + '.json').catch(() => null)).then(j => (j && j[k]) || {}) };
const css = () => { if (document.getElementById('mdcss')) return; const s = document.createElement('style'); s.id = 'mdcss'; s.textContent = `
#abiow{max-width:760px;margin:14px 0 20px}#abiow p{margin:0;color:var(--tx2);font-size:15.5px;line-height:1.6;overflow-wrap:anywhere}#abiow .src{margin-top:8px;color:var(--tx3);font-size:12.5px;line-height:1.45}#abiow .src a{color:inherit}
#abiow .cut{display:-webkit-box;-webkit-line-clamp:4;-webkit-box-orient:vertical;overflow:hidden}#abiow button{all:unset;cursor:pointer;color:var(--f3);font-weight:700;font-size:14px;padding:9px 0}#abiow button[hidden]{display:none}#abiow button:focus-visible{outline:2px solid var(--f3);outline-offset:2px}
#vprof:has(.vbio)~#abiow{display:none}
.mdpv{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:10px}.mdpv li{display:grid;grid-template-columns:48px minmax(0,1fr);gap:12px;align-items:center;min-height:64px;padding:8px 12px 8px 8px;border:1px solid var(--hair);border-radius:14px;background:var(--bg2)}
.mdpv a{display:block;color:var(--tx1);font:700 14.5px/1.3 var(--body);text-decoration:none;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.mdpv a:hover{text-decoration:underline}.mdpv small{display:block;margin-top:2px;color:var(--tx3);font-size:12.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.mdp{all:unset;box-sizing:border-box;cursor:pointer;display:grid;place-items:center;width:48px;height:48px;border-radius:50%;color:#fff;background:conic-gradient(var(--f3) calc(var(--at,0)*1%),transparent 0),var(--bg3)}.mdp svg{grid-area:1/1;width:42px;height:42px;padding:12px;box-sizing:border-box;border-radius:50%;background:var(--bg1)}.mdp:hover svg{color:var(--f3)}.mdp:focus-visible{outline:2px solid var(--f3);outline-offset:2px}.mdp[aria-busy=true] svg{opacity:.4}.mdp:disabled{opacity:.45;cursor:not-allowed}
.mdc{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,300px),1fr));gap:12px}.mdc>div{padding:16px 18px;border:1px solid var(--hair);border-radius:14px;background:var(--bg2);min-width:0}.mdc h4{margin:0 0 8px;font:600 11px/1.3 var(--mono);letter-spacing:.09em;text-transform:uppercase;color:var(--tx3)}.mdc ul{list-style:none;margin:0;padding:0}.mdc li{display:flex;justify-content:space-between;gap:12px;padding:7px 0;font-size:15px}.mdc li+li{border-top:1px solid var(--hair)}.mdc li>:first-child{min-width:0;overflow-wrap:anywhere}.mdc small{flex:none;color:var(--tx3)}
.mdl{display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;margin:10px 0 0;color:var(--tx3);font-size:13.5px}.mdl .mdp{flex:none}.mdf{display:flex;flex-wrap:wrap;gap:4px 16px;color:var(--tx2);font-size:14px}.mdf b{color:var(--tx1)}
.mdv{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0}`; document.head.append(s) };

/* ---- 30-second previews. Deezer's links expire, so each tap asks for a fresh one. One plays at a time; leaving the page stops it. ---- */
const PLAY = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M7 4.5v15l13-7.5z"/></svg>', STOP = '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M6 5h4v14H6zM14 5h4v14h-4z"/></svg>';
let au = null, on = null;
const stop = () => { if (au) { au.pause(); au.removeAttribute('src'); au.load() } if (on) { on.innerHTML = PLAY; on.style.setProperty('--at', 0); on.removeAttribute('aria-busy'); on.setAttribute('aria-label', 'Play a sample of ' + on.dataset.n); on = null } };
addEventListener('hashchange', stop);
const fresh = id => new Promise(ok => { const cb = 'mdz' + Math.random().toString(36).slice(2), s = document.createElement('script'), end = u => { clearTimeout(t); window[cb] = () => { }; s.remove(); ok(u) }, t = setTimeout(() => end(''), 8000);
  window[cb] = j => end(/^https:\/\/[^/]+\.dzcdn\.net\//.test((j || {}).preview || '') ? j.preview : ''); s.onerror = () => end(''); s.src = `https://api.deezer.com/track/${+id}?output=jsonp&callback=${cb}`; document.head.append(s) });
async function tap(b) {
  if (on === b) return stop(); stop(); on = b; b.setAttribute('aria-busy', 'true'); b.setAttribute('aria-label', 'Stop the sample of ' + b.dataset.n);
  /* iPhone only allows sound that starts inside the tap, so the player is woken here and given its link when it arrives */
  au = au || new Audio(); au.src = 'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEARKwAAIhYAQACABAAZGF0YQAAAAA='; au.play().catch(() => { });
  const no = () => { if (on !== b) return; stop(); b.disabled = true; b.setAttribute('aria-label', 'No sample for ' + b.dataset.n); const m = b.parentElement.querySelector('[data-say]'); if (m) m.textContent = 'No sample right now' };
  const u = await fresh(b.dataset.dz); if (on !== b) return; if (!u) return no();
  au.onended = stop; au.onerror = no; au.ontimeupdate = () => { if (on === b && au.duration) b.style.setProperty('--at', au.currentTime / au.duration * 100) };
  au.src = u; au.play().then(() => { if (on !== b) return; b.removeAttribute('aria-busy'); b.innerHTML = STOP }).catch(x => { if (x.name !== 'AbortError') no() });
  V2.ga && V2.ga('sample_play', { track_id: b.dataset.dz });
}
const btn = (z, n) => `<button class="mdp" type="button" data-dz="${+z}" data-n="${e(n)}" aria-label="Play a sample of ${e(n)}" data-track="sample_play">${PLAY}</button>`;
const wire = r => r.querySelectorAll('.mdp').forEach(b => b.onclick = () => tap(b));
const DZ = '30-second samples from <a href="https://www.deezer.com" target="_blank" rel="noopener">Deezer</a>.';

/* ---- artist page ---- */
async function artist(p) {
  const M = await pack(p.k), here = () => TX.st.v === 'artist' && TX.st.ak === p.k; if (!here()) return; css();
  const w = document.getElementById('abiow'), s = document.getElementById('asamp'), c = document.getElementById('acred'), S = M.s || {}, nm = x => TX.songName({ ...x, a: p.a });
  if (w && M.bio) { const b = M.bio; w.innerHTML = `<p class="cut">${e(b.x)}</p><button type="button" hidden>Read more</button><p class="src">Excerpt from <a href="${e(b.u)}" target="_blank" rel="noopener">${e(b.n)} on Wikipedia</a> · <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noopener">CC BY-SA 4.0</a></p>`;
    const t = w.querySelector('.cut'), m = w.querySelector('button'); m.hidden = t.scrollHeight <= t.clientHeight + 2; m.onclick = () => { t.classList.remove('cut'); m.remove() } }
  if (s) { const seen = new Set(), L = (p.songs || []).filter(x => (S[x.id] || {}).z).sort((a, b) => (b.v || 0) - (a.v || 0)).filter(x => { const n = TX.fold(nm(x)).replace(/[^a-z0-9]/g, ''), z = S[x.id].z, dup = seen.has(z) || seen.has(n); seen.add(z); seen.add(n); return !dup }).slice(0, 6);
    if (L.length) { s.innerHTML = `<h3 class="sh">Hear a sample</h3><ul class="mdpv">${L.map(x => `<li>${btn(S[x.id].z, nm(x))}<div><a href="#song-${e(p.k)}.${e(x.id)}">${e(nm(x))}</a><small data-say>${[TX.fmt(x.v) + ' views', S[x.id].b && S[x.id].b + ' BPM'].filter(Boolean).join(' · ')}</small></div></li>`).join('')}</ul><p class="note">${DZ}</p>`; wire(s) } }
  if (c) { /* one count per song and name, from Genius (already on the page) and MusicBrainz */
    const P = {}, W = {}, add = (o, n, k, t) => { const f = TX.fold(n).replace(/[^a-z0-9]/g, '') || n, r = o[f] = o[f] || { n, k: '', s: new Set() }; r.k = r.k || k; r.s.add(t) }; let any = 0, mb = 0;
    for (const x of p.songs || []) { const g = x.cr || {}, m = S[x.id] || {}, t = TX.fold(nm(x)); if (!g.p && !g.x && !g.w && !m.p && !m.w) continue; any++; if (m.p || m.w) mb++;
      [...(g.p || []), ...(m.p || [])].forEach(([k, n]) => add(P, n, k, t)); (g.x || []).forEach(n => add(P, n, '', t)); [...(g.w || []), ...(m.w || [])].forEach(n => add(W, n, '', t)) }
    const top = o => Object.values(o).sort((a, b) => b.s.size - a.s.size || a.n.localeCompare(b.n)).slice(0, 8), box = (h, o) => { const l = top(o); return l.length ? `<div><h4>${h}</h4><ul>${l.map(x => `<li>${x.k ? `<a href="#producer-${e(x.k)}">${e(x.n)}</a>` : `<span>${e(x.n)}</span>`}<small>${x.s.size} song${x.s.size > 1 ? 's' : ''}</small></li>`).join('')}</ul></div>` : '' }, h = box('Produced by', P) + box('Written by', W);
    if (h) c.innerHTML = `<h3 class="sh">Behind the songs</h3><div class="mdc">${h}</div><p class="note">From the ${any} song${any > 1 ? 's' : ''} with public credits so far. Sources: Genius${mb ? ' and <a href="https://musicbrainz.org" target="_blank" rel="noopener">MusicBrainz</a>' : ''}.</p>` }
}

/* ---- song page: a sample by the Listen links, then credits Genius did not have, label, tempo and codes.
   MusicBrainz's date (field d) is for one recording, often a later one than the song's real debut, so it is not shown. ---- */
async function song(k, id, name) {
  const x = ((await pack(k)).s || {})[id]; if (!x || TX.st.v !== 'song' || !document.getElementById('mdsong')) return; css();
  const s = document.getElementById('mdsong'), f = document.getElementById('mdfacts');
  if (x.z) { s.innerHTML = `<div class="mdl">${btn(x.z, name)}<span data-say>Hear a sample</span><span>· ${DZ}</span></div>`; wire(s) }
  const cr = document.getElementById('sgcr'), has = t => cr && [...cr.querySelectorAll('b')].some(b => b.textContent === t), L = [];
  if (x.p && !has('Produced by')) L.push(`<div><b>Produced by</b> ${x.p.map(([q, n]) => q ? `<a href="#producer-${e(q)}">${e(n)}</a>` : e(n)).join(', ')}</div>`);
  if (x.w && !has('Written by')) L.push(`<div><b>Written by</b> ${x.w.map(e).join(', ')}</div>`);
  const F = [x.l && ['Label', e(x.l)], x.b && ['Tempo', x.b + ' BPM'], x.i && ['ISRC', e(x.i)]].filter(Boolean);
  if (F.length) L.push(`<div class="mdf">${F.map(([a, b]) => `<span>${a} <b>${b}</b></span>`).join('')}</div>`);
  if (L.length && f) f.innerHTML = `${has('Produced by') || has('Written by') ? '' : '<h3 class="sh">Credits</h3>'}<div class="sgcr" style="margin-top:8px">${L.join('')}</div><p class="note">${[x.m && `<a href="https://musicbrainz.org/recording/${e(x.m)}" target="_blank" rel="noopener">MusicBrainz</a>`, (x.z || x.b || x.l) && 'Deezer'].filter(Boolean).join(' and ')} data.</p>`;
}

/* ---- modern Bible versions in the scripture box, only when functions/api/scripture.js has a key and the licence allows it ---- */
let VS = null;
async function verses(el, rows, books) {
  VS = VS || fetch('/api/scripture').then(r => r.ok && /json/.test(r.headers.get('content-type')) ? r.json() : {}).then(j => j.versions || []).catch(() => []); const l = await VS, box = el.querySelector('.scv');
  if (!l.length || !box || !rows.length) return; css();
  const cards = [...box.querySelectorAll('.kjv')], was = cards.map(c => c.innerHTML), q = rows.slice(0, 8).map(([b, c, v, to]) => `${books[b][0]}.${c}.${v}-${Math.min(to || v, v + 4)}`).join(',');
  box.insertAdjacentHTML('beforebegin', `<div class="mdv" role="group" aria-label="Bible version"><button class="pill" type="button" data-bv="" aria-pressed="true">TORCH's Bible</button>${l.map(x => `<button class="pill" type="button" data-bv="${e(x.id)}" aria-pressed="false">${e(x.ab)}</button>`).join('')}</div>`);
  box.insertAdjacentHTML('afterend', '<p class="note" data-bvc role="status"></p>'); const G = el.querySelectorAll('[data-bv]'), say = el.querySelector('[data-bvc]'); let turn = 0;
  G.forEach(b => b.onclick = async () => { const me = ++turn, v = b.dataset.bv, mark = () => G.forEach(x => x.setAttribute('aria-pressed', x === b));
    if (!v) { mark(); say.textContent = ''; cards.forEach((c, i) => c.innerHTML = was[i]); return }
    say.textContent = 'Loading…'; const j = await fetch(`/api/scripture?v=${v}&ref=${q}`).then(r => r.ok ? r.json() : null).catch(() => null); if (me !== turn) return;
    if (!j) { say.textContent = 'That version did not load. Try again in a minute.'; return } mark();
    j.p.forEach((x, i) => { if (cards[i]) cards[i].textContent = `${x.text} (${b.textContent})` }); say.innerHTML = `${e(j.copyright)} <a href="${e(j.link)}" target="_blank" rel="noopener">${e(j.link.replace(/^https:\/\/(www\.)?/, ''))}</a>`;
    if ((j.fums || []).length) { /* API.Bible asks every site to report which verses were shown */
      if (!window.fums) { window.fumsData = window.fumsData || []; window.fums = function () { window.fumsData.push(arguments) }; const s = document.createElement('script'); s.async = true; s.src = 'https://pkg.api.bible/fumsV3.min.js'; document.head.append(s) }
      window.fums('trackView', j.fums) } });
}
export default { artist, song, verses };
