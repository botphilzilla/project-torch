/* Quick-Peek: a drawer over the page you are on. The page underneath does not move.
   The close button and the action buttons stay put; only the part between them scrolls, and only when it has to. */
const { $ } = V2; const e = s => TX.esc(s);
function open(o) {
  const d = V2.dialog('drawer peek', `<div id="pk"><div class="pks"><div class="pkv v2shim"></div><div class="v2pad"><h2 class="v2h2">${e(o.n)}</h2><p class="v2p">${e(o.a || o.g || '')}</p><div class="pkm">${'<div class="v2shim" style="height:66px"></div>'.repeat(3)}</div></div></div></div>`, 'Quick look: ' + o.n);
  V2.ga('peek_open', { type: o.t });
  TX.artFile(o.k).then(p => { if (!d.open) return; const el = $('#pk', d);
    if (!p) { el.innerHTML = `<div class="v2pad"><h2 class="v2h2">${e(o.n)}</h2><p class="v2p" style="margin:10px 0 18px">No tracked songs for this artist yet.</p><a class="v2btn p" href="${V2.href(o)}">Open Full Profile →</a></div>`; return }
    const z = p.v2 || {}, s = o.t === 's' ? (p.songs || []).find(x => x.id === o.id) : (p.songs || []).slice().sort((a, b) => (a.dr || 9e3) - (b.dr || 9e3) || b.v - a.v)[0], r = o.t === 's' ? (s || {}).dr : z.dr, sp = o.t === 's' ? (s || {}).sp || z.sp : z.sp;
    const full = { ...o, n: o.t === 'a' ? p.a : o.n, a: p.a, g: p.g, r: r || 0 }, ch = Object.entries((o.t === 's' ? (s || {}).c : p.charts) || {}).filter(([, c]) => c.pk).sort((a, b) => a[1].pk - b[1].pk).slice(0, 3), wh = o.t === 's' && s && s.wh ? s.wh.slice(0, 4) : [];
    /* only what is known: an artist with too few daily readings has no momentum yet, so the best peak takes that place */
    const pk = (Object.values((o.t === 's' ? (s || {}).c : p.charts) || {}).map(c => c.pk).filter(Boolean).sort((a, b) => a - b))[0], K = [[r && '#' + r, 'Daily chart'], [z.m && z.m.toFixed(2) + '×', o.t === 's' ? 'Artist momentum' : 'Momentum'], [z.sc, 'TORCH Score'], [pk && '#' + pk, 'Best peak']].filter(x => x[0]).slice(0, 3);
    el.innerHTML = `<div class="pks">${s ? `<div class="pkv">${TX.ytLite(s.id, s.t)}</div>` : ''}<div class="v2pad"><div style="display:flex;justify-content:space-between;gap:12px;align-items:start"><div style="min-width:0"><h2 class="v2h2">${e(full.n)}</h2><p style="margin:7px 0 0">${o.t === 's' ? `<a href="#artist-${e(p.k)}" data-track="peek_artist_open">${e(p.a)}</a> · ` : ''}<span class="v2s">${e(p.g || '')}${p.c ? ' · ' + e(p.c) : ''}</span></p></div>${V2.star(full)}</div>
    ${K.length ? `<div class="pkm">${K.map(([a, b]) => `<div><b>${a}</b><small>${b}</small></div>`).join('')}</div>` : ''}
    ${sp ? `<div class="v2card pkt"><p class="v2k0">Daily trend</p>${V2.spark(sp, 340, 56).replace('width="340"', 'width="100%" preserveAspectRatio="none"')}</div>` : ''}
    ${ch.length || wh.length ? `<ul class="v2list pkl">${ch.map(([n, c]) => `<li style="display:flex;justify-content:space-between;gap:12px"><span>${e(n)}</span><span class="v2n">${c.now ? '#' + c.now : 'off'} · peak #${c.pk}</span></li>`).join('') || wh.map(([n, c, g]) => `<li style="display:flex;justify-content:space-between;gap:12px"><span>${e(c ? TX.RNAME(c) + (g === 'All' ? '' : ' · ' + g) : g === 'All' ? 'Hot 100' : g + ' Hot 50')}</span><span class="v2n">#${n}</span></li>`).join('')}</ul>` : ''}
    ${(p.why || [])[0] ? `<p class="v2s pkw"><b style="color:var(--tx2)">Possible reason it moved:</b> ${e(p.why[0].x)}</p>` : ''}
    </div></div><div class="pka"><a class="v2btn p" href="${V2.href(full)}" data-track="peek_full_open">Open Full Profile →</a><div><button class="v2btn" type="button" data-card="${e(JSON.stringify(full))}" data-track="peek_card_share">Share Rank Card</button><a class="v2btn" href="#compare-${o.t === 'a' ? 'a:' + e(p.k) : 's:' + e(p.k) + '.' + e(o.id)}" data-track="peek_compare_open">Compare</a></div></div>` });
}
export default { open };
