/* What each membership adds, in words. V2.lock(key) opens it. One dialog, one button, never a second prompt on the page. */
const { $ } = V2;
const W = {
  radar: ['See the whole breakout list', 'Free shows the top 10 on Radar. Torchbearer opens the top 50 and lets you sort by stage, genre and country.'],
  countdown: ['Be there when it turns over', 'Free shows the next 12 milestones. Torchbearer opens the next 50.'],
  compare: ['Line up four at once', 'Free compares two artists or songs. Torchbearer compares four.'],
  deep: ['The chart keeps going', 'The TORCH 1000 picks up where the Hot 100 stops. Torchbearer opens #101 to #250. Pro opens all of it.'],
  deep1000: ['Open the full TORCH 1000', 'Torchbearer stops at #250. Pro ranks up to 1,000 deep on every chart, and shows where each of an artist’s songs stands.'],
  birthday: ['See the whole week', 'Free shows one release from your birthday. Torchbearer opens the full week, year by year.'],
  first: ['Put a timestamp on it', 'Torchbearer has TORCH itself record the date and rank when you star an artist, so your card is real proof.'],
  perks: ['Make your profile yours', 'Torchbearer adds profile themes, badge frames, your numbered Founding card, a monthly streak and a community vote that counts twice.'],
  drop: ['First look at the Archive Drop', 'Torchbearer gets new pieces 24 hours early and money off at jesusvintage.com.'],
  radar50: ['Work the full Radar', 'Torchbearer stops at the top 50. Pro opens every artist we measure.'],
  countdown50: ['Plan the post before it happens', 'Torchbearer stops at 50. Pro shows every countdown running.'],
  compare4: ['Compare a whole bill', 'Torchbearer lines up four. Pro lines up ten, for a festival, a roster or a playlist.'],
  why: ['See every possible reason', 'Pro shows the full timeline: releases, shows, headlines and church use, side by side.'],
  insights: ['Open every cut', 'Pro breaks the numbers down by country, by decade and by genre over time.'],
  workspace: ['Keep your own lists', 'Pro saves shortlists, alert rules and ranked exports.'],
  onesheet: ['Make a clean one-sheet', 'Pro takes the TORCH mark off, adds momentum and church use, and lets you write the bio, quotes and booking contact.'],
  pew: ['See the full church list', 'Pro opens every song churches are singing next to its chart rank.'],
  smap: ['Open every chapter', 'Pro opens every song tied to every chapter.'],
  team: ['Put your name on it', 'Team adds your logo and color, five seats, and one-sheets for a whole tour package.'],
  labs: ['Try new features first', 'Torchbearer, Pro and Team members switch on features TORCH is still building, and vote on what launches next.'],
  procards: ['See how it is really moving', 'Pro opens velocity and retention, producer and writer credits, and church rotation with Scripture on every artist, song and album.'],
  credits: ['See who is behind the songs', 'Pro opens the quarterly Producer and Writer Leaderboard, and every credit graph.'],
  rules: ['Hear about it first', 'Pro watches an artist, song or album for you: entering the Top 50, a 10-spot jump, or new churches singing it.'],
  studio: ['Write what nobody has written yet', 'Pro opens the Songwriter Studio: Bible passages churches are teaching that few songs use, a private Draft Vault, and 25 song reviews a month.'],
  api: ['Put your roster to work', V2.TEAM_API ? 'Team adds live one-sheet links, a private read-only API and white-label embeds for up to 3 websites.' : 'Team adds live one-sheet links in your branding. One link per artist or tour package, with fresh numbers every night.'],
  pro: ['Know before the chart does', 'Pro opens the full Radar, every Insight, the Workspace and clean one-sheets.']
};
const PRICE = ['', '$4.99 a month or $49 a year', '$14.99 a month or $149 a year', '$49 a month or $490 a year'];
function open(k) {
  const n = V2.NEED[k] || 2, w = W[k] || W.pro, soon = !V2.sell();
  if (soon) return void V2.dialog('modal', `<div class="v2pad"><h2 class="v2h2">Coming with memberships</h2><p class="v2p" style="margin:12px 0 18px">${k === 'compare' ? 'Compare lines up 2 at a time for now. Remove one to add another.' : 'This part opens when TORCH memberships do. The charts stay free.'}</p><button class="v2btn p" type="button" data-ok>OK</button></div>`, 'Coming soon').querySelector('[data-ok]').addEventListener('click', () => V2.closeAll());
  const d = V2.dialog('modal', `<div class="v2pad"><p class="v2e"><span class="v2tag${n > 1 ? ' gold' : ''}">${V2.TIERS[n]}</span></p><h2 class="v2h2" style="margin:12px 0 10px">${w[0]}</h2><p class="v2p" style="margin:0 0 6px">${w[1]}</p><p class="v2s" style="margin:0 0 20px">${n === 2 && !V2.fan() ? `First ${V2.TRIAL} days free, then ${PRICE[n]}` : PRICE[n]}. Memberships help keep TORCH running and the charts free. Paying never changes a chart position.</p><div style="display:flex;gap:10px;flex-wrap:wrap">${V2.preview ? `<button class="v2btn ${n > 1 ? 'gold' : 'p'}" type="button" data-try data-track="gate_${V2.TIERS[n].toLowerCase()}_try">Try ${V2.TIERS[n]} in This Preview</button>` : ''}<a class="v2btn${V2.preview ? '' : n > 1 ? ' gold' : ' p'}" href="#pro" data-track="gate_plans_open">Compare Plans</a></div></div>`, V2.TIERS[n]);
  const t = $('[data-try]', d); if (t) t.onclick = () => { V2.closeAll(); V2.setTier(n); V2.toast(`${V2.TIERS[n]} is on in this preview.`) };
  $('a[href="#pro"]', d).onclick = () => V2.closeAll()
}
export default { open };
