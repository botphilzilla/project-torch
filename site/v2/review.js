/* Only on review.torchcharts.com (docs/review.md): a line on top that says what this account is, and a few starred artists so the
   pages that work from this device are not empty. The rest of the samples come with the account (server/review.js). */
const { LS, save } = V2, W = [['skillet', 'Skillet', 'Rock & Metal', 214, 41], ['forrestfrank', 'Forrest Frank', 'CCM / Pop', 163, 33], ['philwickham', 'Phil Wickham', 'Praise & Worship', 128, 26], ['annewilson', 'Anne Wilson', 'CCM / Pop', 305, 12]];
function start() {
  if (!LS('torch-watch', null)) save('torch-watch', W.map(([k, n, g, r, d]) => { const at = Date.now() - d * 864e5; return { t: 'a', k, n, g, r, at, d: new Date(at).toISOString().slice(0, 10) } }));
  const b = document.createElement('aside'); b.id = 'v2rv'; b.setAttribute('aria-label', 'About this account');
  b.innerHTML = '<style>#v2rv{margin:0 auto;padding:11px 16px;background:#111C33;border-bottom:1px solid var(--hair2);font:500 14px/1.45 var(--body);color:var(--tx2)}#v2rv a{color:var(--tx1);font-weight:700;white-space:nowrap}@media(min-width:1100px){#v2rv{margin-left:236px}}</style><b style="color:var(--tx1)">Reviewer account, Team plan.</b> Charts and ranks are real. The saved lists, dates, names and branding are samples. Memberships are not on sale. <a href="#pro">See everything it opens</a>';
  const at = document.querySelector('.top'); at ? at.after(b) : document.body.prepend(b);
  /* theme, frame and Team branding saved in the account */
  V2.topbar(); V2.load('members').then(m => { m.lookPull().catch(() => {}); return m.teamPull() }).catch(() => {})
}
export default { start };
