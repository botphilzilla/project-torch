/* how often does a lazy page never start, per page, in this engine? */
const { webkit, devices } = require(process.env.PW);
(async () => {
  const b = await webkit.launch(), res = {};
  const one = async (pg, wait) => {
    const c = await b.newContext({ ...devices['iPhone 14'], viewport: { width: 375, height: 812 } }), p = await c.newPage();
    try {
      await c.route('**/*', x => x.request().url().startsWith('http://localhost:8130') ? x.continue() : x.abort());
      await p.goto('http://localhost:8130/'); await p.waitForFunction(() => window.TX && TX.D && window.V2 && !document.querySelector('#view .v2sk'), null, { timeout: 15000 }); await p.waitForTimeout(wait);
      await p.evaluate(h => { location.hash = '#' + h }, pg);
      const ok = await p.waitForFunction(h => TX.st.v === h && document.querySelector('#view h1') && document.querySelector('#view').innerText.length > 80, pg, { timeout: 12000 }).then(() => 1, () => 0);
      let after = ''; if (!ok) after = await p.evaluate(async h => { const t = ms => new Promise(r => setTimeout(() => r('hung'), ms)); const a = await Promise.race([V2._m && V2._m[h] ? V2._m[h].then(() => 'loaded', () => 'error') : 'none', t(2000)]); const b = await Promise.race([import('/v2/' + h + '.js?fresh=' + Date.now()).then(() => 'loaded', () => 'error'), t(4000)]); return a + ', fresh import ' + b + ', skeleton ' + !!document.querySelector('#view .v2sk') + ', st ' + TX.st.v }, pg).catch(e => e.message.slice(0, 90));
      const r = res[pg] = res[pg] || [0, 0]; r[ok ? 0 : 1]++; if (!ok) console.log('hang', pg, wait, after);
    } catch (e) { console.log('hang', pg, 'setup', e.message.split('\n')[0]) }
    await c.close();
  };
  const jobs = []; for (let i = 0; i < 8; i++) for (const pg of ['podcasts', 'archive', 'compare']) jobs.push([pg, i % 2 ? 700 : 4000]);
  await Promise.all([0, 1].map(async () => { while (jobs.length) await one(...jobs.shift()) }));
  console.log('diag [worked, hung]', JSON.stringify(res)); await b.close();
})().catch(e => { console.log('diag error', e.message); process.exit(1) });
