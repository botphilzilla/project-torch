/* Bubbling Under: #101 to #250 below a Hot 100 or Top Artists list, for Torchbearer and up (data: d/m1/x, see functions/_middleware.js). */
async function mount(el, { kind, key }) {
  if (!el) return; const [p, r, g] = key.split('|'), song = kind === 'songs';
  if (!V2.fan()) { if (V2.sell()) el.innerHTML = V2.prompt('deep', `<b>Bubbling Under: #101 to #250.</b> The ${song ? 'songs' : 'artists'} closest to breaking in. Torchbearer opens them.`); return }
  const per = p === 'day' || p === 'month' ? p : 'week', j = await TX.jget(`d/m1/x/${per}-${r === 'World' ? 'w-' + TX.cslug(g) : 'r-' + TX.cslug(r)}.json`).catch(() => null), o = j && (r === 'World' ? j : j[g]), l = o && o[song ? 's' : 'a'];
  if (!l || !l.length || !el.isConnected) return; Object.assign(TX.D.av, o.av || {});
  const show = () => { const st = TX.st; V2._deep = { key, l: l.map((x, i) => ({ ...x, r: 101 + i })) }; st.n = 100 + l.length; TX.render() };
  el.innerHTML = `<div class="v2card" style="display:flex;gap:14px;align-items:center;justify-content:space-between;flex-wrap:wrap;margin-top:16px"><div><h2 class="v2h3">Bubbling Under</h2><p class="v2s" style="margin:4px 0 0">#101 to #${100 + l.length}: the ones closest to breaking in.</p></div><button class="v2btn p sm" type="button" data-track="chart_bubbling_open">Show #101 to #${100 + l.length}</button></div>`;
  el.querySelector('button').onclick = () => { const y = scrollY; show(); requestAnimationFrame(() => scrollTo(0, y)) }
}
export default { mount };
