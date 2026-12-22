/* The TORCH 1000: what comes after #100 on a Hot 100 or Top Artists list. Torchbearer opens #101 to #250 (d/m1/x), Pro and Team
   the rest (d/m2/x). Cloudflare checks the membership before it sends either file: functions/_middleware.js. */
const num = n => n.toLocaleString('en-US');
const box = (what, line, btn, track) => `<div class="v2card" style="display:flex;gap:14px;align-items:center;justify-content:space-between;flex-wrap:wrap;margin-top:16px"><div><h2 class="v2h3">${what}</h2><p class="v2s" style="margin:4px 0 0">${line}</p></div><button class="v2btn p sm" type="button" data-track="${track}">${btn}</button></div>`;
async function mount(el, { kind, key }) {
  if (!el) return; const [p, r, g] = key.split('|'), song = kind === 'songs', f = song ? 's' : 'a';
  if (V2._deep && V2._deep.key === key) { if (V2._deep.rest && V2.sell()) el.innerHTML = V2.prompt('deep1000', '<b>The TORCH 1000 keeps going.</b> Pro opens every position after #250.'); return }
  if (!V2.fan()) { if (V2.sell()) el.innerHTML = V2.prompt('deep', `<b>The TORCH 1000 starts here.</b> Torchbearer opens #101 to #250. Pro opens every ${song ? 'song' : 'artist'} down to #1,000.`); return }
  const per = p === 'day' || p === 'month' ? p : 'week', W = r === 'World', get = u => TX.jget('d/' + u + '.json').catch(() => null);
  const [a, b] = await Promise.all([get(`m1/x/${per}-${W ? 'w-' + TX.cslug(g) : 'r-' + TX.cslug(r)}`), V2.pro() ? get(`m2/x/${per}-${W ? 'w-' + TX.cslug(g) : 'r-' + TX.cslug(r) + '--' + TX.cslug(g)}`) : null]);
  const o = a && (W ? a : a[g]), l = ((o && o[f]) || []).concat((b && b[f]) || []); if (!l.length || !el.isConnected) return;
  Object.assign(TX.D.av, o.av || {}, (b && b.av) || {}); const end = num(100 + l.length);
  el.innerHTML = box('The TORCH 1000', `This chart keeps going, from #101 to #${end}.`, `Show #101 to #${end}`, 'chart_torch1000_open');
  el.querySelector('button').onclick = () => { const y = scrollY; V2._deep = { key, rest: !V2.pro() && l.length === 150, l: l.map((x, i) => ({ ...x, r: 101 + i })) }; TX.st.n = 250; TX.render(); requestAnimationFrame(() => scrollTo(0, y)) }
}
/* Pro and Team: every song's place on the main chart, down to #1,000, on the artist page. rk = {video id: [main chart, genre chart, genre]} */
async function ranks(p) {
  const t = document.getElementById('asongs'); if (!t || !(p.songs || []).length) return; const { rk } = await V2.extra(p.k); if (!t.isConnected || t.dataset.rk) return; t.dataset.rk = 1;
  const R = rk || {}, on = p.songs.filter(s => (R[s.id] || [])[0]), at = on.map(s => R[s.id][0]), best = Math.min(...at), n = new Set(at).size, day = TX.D.periods.day ? 'Daily rank' : 'Rank';
  const cell = s => { const [m, g, gn] = R[s.id] || [0, 0, '']; return `<td class="rk1">${m ? `<b>#${num(m)}</b>` : '<small>Past #1,000</small>'}${g ? `<small>#${num(g)} ${TX.esc(gn)}</small>` : ''}</td>` };
  const rows = [...t.tBodies[0].rows]; if (rows.length !== p.songs.length) return; t.tHead.rows[0].cells[0].insertAdjacentHTML('afterend', `<th>${day}</th>`);
  rows.forEach((tr, i) => tr.cells[0].insertAdjacentHTML('afterend', cell(p.songs[i])));
  rows.map((tr, i) => [(R[p.songs[i].id] || [])[0] || 9e4, (R[p.songs[i].id] || [])[1] || 9e4, i, tr]).sort((a, b) => a[0] - b[0] || a[1] - b[1] || a[2] - b[2]).forEach(x => t.tBodies[0].append(x[3]));
  (t.closest('.scroll') || t).insertAdjacentHTML('beforebegin', `<p class="v2s rk1n">${on.length ? `<b>${n} ${n === 1 ? 'song' : 'songs'}</b> in the TORCH 1000 today. Best: <b>#${num(best)}</b>.${n < on.length ? ' Uploads of the same song share one rank.' : ''}` : 'None of these songs are in the TORCH 1000 today.'}</p>`)
}
export default { mount, ranks };
