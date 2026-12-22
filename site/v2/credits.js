/* #credits: Producer and Writer Leaderboard for the quarter. 100 points for each day at No. 1 on the Torch Hot 100, down to 1 at No. 100. */
const { $, $$ } = V2; const e = s => TX.esc(s); let tab = 'p';
async function render(view) {
  const head = `<p class="v2e"><span class="v2tag gold">Pro</span></p><h1 class="v2h" style="margin:12px 0 14px">The people behind the songs</h1>`;
  if (!V2.pro()) { view.innerHTML = `<div class="v2">${head}<p class="v2p">Every quarter TORCH ranks the producers and writers whose songs spend the most time on the Hot 100.</p><div style="height:18px"></div>${V2.prompt('credits', '<b>See who is behind the Hot 100.</b> Pro opens the quarterly Producer and Writer Leaderboard and every credit graph.') || V2.empty('Coming with memberships', 'Producer and writer credits on song pages stay free.', '')}<p style="margin:22px 0 0"><a class="v2btn" href="#producers" data-track="credits_producers_open">Browse Producers, free</a></p></div>` + V2.onward(); return seo() }
  const J = await TX.jget('d/m2/credits.json').catch(() => null); if (!J) { view.innerHTML = '<div class="v2">' + head + V2.empty('The leaderboard did not load', 'Try again in a moment.', '') + '</div>'; return }
  const L = J[tab], who = r => r[1] ? `<a href="#producer-${e(r[1])}">${e(r[0])}</a>` : r[2] ? `<a href="#artist-${e(r[2])}">${e(r[0])}</a>` : e(r[0]);
  view.innerHTML = `<div class="v2">${head}<p class="v2p">${e(J.q)}, counting from ${e(TX.fmtD(J.since))}, when TORCH's charts began. A day at No. 1 on the Hot 100 is worth 100 points, a day at No. 100 is worth 1.</p>
  <div role="group" aria-label="Who" style="display:flex;gap:8px;margin:20px 0 16px">${[['p', 'Producers'], ['w', 'Writers']].map(([k, n]) => `<button class="cp2" type="button" data-t="${k}" aria-pressed="${tab === k}" data-track="credits_${k}_tab">${n}</button>`).join('')}</div>
  <div class="v2card v2scroll"><table class="v2t crt"><thead><tr><th class="r">#</th><th>Name</th><th class="r">Points</th><th class="r">Peak</th><th class="r">In the TORCH 1000 today</th></tr></thead><tbody>${L.map((r, i) => `<tr><td class="r">${i + 1}</td><td style="white-space:normal;min-width:210px"><b>${who(r)}</b><br><span class="v2s">${r[6].map(s => `<a href="#song-${e(s[1])}.${e(s[0])}" style="color:inherit">${e(TX.songName({ t: s[2], a: s[3] }))}</a>`).join(', ')}</span></td><td class="r">${TX.fmt(r[3])}</td><td class="r">#${r[4]}</td><td class="r">${r[5]}</td></tr>`).join('')}</tbody></table></div>
  <p class="v2s" style="margin-top:14px">Based on the credits TORCH has on file. A song with no credits yet can't score for anyone. Nothing here changes a chart position.</p></div>` + V2.onward();
  $$('[data-t]', view).forEach(b => b.onclick = () => { tab = b.dataset.t; const y = scrollY; render(view).then(() => scrollTo(0, y)) }); seo()
}
const seo = () => V2.seo({ t: 'Producer and Writer Leaderboard', d: 'The producers and writers behind the Torch Hot 100 this quarter.' });
export default { render };
