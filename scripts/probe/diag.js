const { webkit, devices } = require(process.env.PW);
(async () => {
  const b = await webkit.launch();
  for (const mode of ['hash', 'direct', 'slowhash']) {
    const c = await b.newContext({ ...devices['iPhone 14'], viewport: { width: 375, height: 812 } }), p = await c.newPage();
    await c.route('**/*', x => x.request().url().startsWith('http://localhost:8130') ? x.continue() : x.abort());
    p.on('pageerror', e => console.log(mode, 'pageerror', e.message)); p.on('console', m => console.log(mode, 'console', m.type(), m.text().slice(0, 200)));
    p.on('requestfailed', r => { if (r.url().includes('localhost')) console.log(mode, 'failed', r.url(), r.failure().errorText) });
    p.on('response', r => { if (/podcasts|pod\//.test(r.url())) console.log(mode, 'got', r.status(), r.url()) });
    await p.goto('http://localhost:8130/' + (mode === 'direct' ? '#podcasts' : ''));
    if (mode !== 'direct') { await p.waitForFunction(() => window.TX && TX.D && !document.querySelector('#view .v2sk'), null, { timeout: 15000 }); await p.waitForSelector('#v2pvb button'); await p.waitForTimeout(mode === 'hash' ? 700 : 4000); await p.evaluate(() => { location.hash = '#podcasts' }) }
    const t = Date.now(); const ok = await p.waitForSelector('.pce [data-ep]', { timeout: 20000 }).then(() => 1, () => 0);
    console.log(mode, 'cards', ok, Date.now() - t, 'ms', await p.evaluate(() => JSON.stringify({ h: location.hash, v: TX.st.v, n: document.querySelectorAll('.pce').length, vis: document.visibilityState, view: document.querySelector('#view').innerText.slice(0, 300) })));
    await c.close();
  }
  await b.close();
})().catch(e => { console.log('diag error', e.message); process.exit(1) });
