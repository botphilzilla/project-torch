// Shared data for the design mockups: real Torch data from the live site.
window.T = {
  esc: s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),
  fmt: n => n == null ? '' : n >= 1e6 ? (n/1e6).toFixed(n >= 1e7 ? 0 : 1) + 'M' : n >= 1e3 ? (n/1e3).toFixed(n >= 1e4 ? 0 : 1) + 'K' : String(n),
  th: id => 'https://i.ytimg.com/vi/' + id + '/hqdefault.jpg',
  mx: id => 'https://i.ytimg.com/vi/' + id + '/maxresdefault.jpg',
  av: h => h ? 'https://yt3.googleusercontent.com/' + h + '=s240-c-k-c0x00ffffff-no-rj' : '',
  title: s => s.replace(/\s*[\(\[][^\)\]]*(official|video|lyric|audio|visuali|ao vivo|live)[^\)\]]*[\)\]]/ig, '').replace(/\s*\|\s*.*$/, '').trim(),
  move: x => x.lw == null ? 'NEW' : x.lw > x.r ? '▲' + (x.lw - x.r) : x.lw < x.r ? '▼' + (x.r - x.lw) : '–',
  load: () => Promise.all([fetch('../data.json').then(r => r.json()), fetch('../media.json').then(r => r.json()).catch(() => null)])
    .then(([d, m]) => {
      d.songs.All.forEach((x, i) => x.r = i + 1); d.artists.All.forEach((x, i) => x.r = i + 1);
      const split = t => { const p = t.split(/\s+[-–|]\s+/); return p.length > 1 ? p.slice(1).join(' - ') : t };
      d.top = d.songs.All.slice(0, 10).map(x => ({...x, song: T.title(split(x.t)) || x.t}));
      d.arts = d.artists.All.slice(0, 8);
      d.media = m ? m.charts.All.slice(0, 6).map(([k]) => m.outlets[k]) : [];
      d.creators = m ? (m.charts['cr:All'] || []).slice(0, 6).map(([k]) => m.outlets[k]) : [];
      return d;
    })
};
