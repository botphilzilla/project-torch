/* Every show in the real page, in Chrome, first as is and then with the download counters blocked like an ad blocker does. */
const { chromium } = require(process.env.PW), fs = require('fs');
const TR = /podtrac\.com|pscrb\.fm|mgln\.ai|pdst\.fm|claritaspod|byspotify|gum\.fm|clrtpod|podderapp/;
(async () => {
  const b = await chromium.launch({ channel: 'chrome', args: ['--autoplay-policy=no-user-gesture-required', '--mute-audio'] });
  const keys = JSON.parse(fs.readFileSync('site/pod/audio.json')).shows.map(s => s.k); let bad = 0;
  const one = async (k, block) => {
    const c = await b.newContext({ viewport: { width: 1280, height: 850 } }), p = await c.newPage();
    if (block) await c.route(u => TR.test(u.hostname), r => r.abort());
    try {
      await p.goto('http://localhost:8130/#podcasts'); await p.waitForSelector(`#pca [data-aud="${k}"]`, { timeout: 30000 }); await p.click(`#pca [data-aud="${k}"]`); await p.waitForSelector('[data-ai]');
      const ready = await p.waitForFunction(() => document.querySelector('.podp audio').duration > 0, null, { timeout: 25000 }).then(() => 1, () => 0);
      const n = await p.locator('[data-ai]').count(); await p.locator('[data-ai]').nth(Math.min(1, n - 1)).click();
      const ok = await p.waitForFunction(() => document.querySelector('.podp audio').currentTime > .5, null, { timeout: 25000 }).then(() => 1, () => 0);
      if (!ready || !ok) bad++;
      console.log(ready && ok ? 'ok   ' : 'FAIL ', block ? 'blocked' : 'open   ', k, 'ready', ready, 'plays', ok, ok ? '' : await p.locator('#podnow').innerText());
    } catch (e) { bad++; console.log('FAIL ', block ? 'blocked' : 'open   ', k, e.message.split('\n')[0]) }
    await c.close();
  };
  const jobs = keys.flatMap(k => [[k, false], [k, true]]);
  await Promise.all([...Array(6)].map(async () => { while (jobs.length) await one(...jobs.shift()) }));
  await b.close(); console.log('done, failures:', bad); process.exit(bad ? 1 : 0);
})();
