/* iPhone tap test for the V2 preview, in WebKit (Safari's engine) at 375px.
   URL=http://localhost:8130 PASS='...' node scripts/tap_test.js
   PASS is only needed when the site is behind preview/_middleware.js. Stops with an error if any tap does nothing. */
const { webkit, devices } = require(process.env.PW || 'playwright');
const URL0 = process.env.URL || 'http://localhost:8000', PASS = process.env.PASS || '';
let bad = 0;
const check = (name, ok, more = '') => { console.log((ok ? 'ok    ' : 'FAIL  ') + name + (more ? '  ' + more : '')); if (!ok) bad++; };

async function open(browser, cookie, { hash = '', block } = {}) {
  const c = await browser.newContext({ ...devices['iPhone 14'], viewport: { width: 375, height: 812 }, locale: 'en-US' });
  if (cookie) await c.addCookies([{ name: 'torch_preview', value: cookie, url: URL0 }]);
  const p = await c.newPage(), seen = {}; p.errors = [];
  await c.route('**/*', x => { const u = x.request().url(); if (!u.startsWith(URL0)) return x.abort(); if (block && block(u, seen)) return x.fulfill({ status: 503, body: 'error 1102' }); return x.continue(); });
  p.on('pageerror', e => { p.errors.push(e.message); console.log('      script error: ' + e.message) });
  p.on('response', r => { if (r.url().startsWith(URL0) && r.status() >= 400 && !block) p.errors.push(r.status() + ' ' + r.url()); });
  await p.goto(URL0 + '/' + hash);
  return p;
}
const ready = p => p.waitForFunction(() => window.TX && TX.D && !document.querySelector('#view .v2sk'), null, { timeout: 15000 });
/* a real touch in the middle of the element, wherever it is on screen */
async function tap(p, sel) {
  const l = p.locator(sel).first(); await l.scrollIntoViewIfNeeded();
  /* a sheet may still be sliding in: wait until the target holds still, as a person would */
  let b = await l.boundingBox(), was = ''; for (let i = 0; i < 25; i++) { await p.waitForTimeout(80); b = await l.boundingBox(); const at = JSON.stringify(b); if (b && at === was) break; was = at; }
  await p.touchscreen.tap(b.x + b.width / 2, b.y + b.height / 2); await p.waitForTimeout(350);
}
/* what a finger would hit on every visible link and button; anything else on top is a problem */
const covered = p => p.evaluate(async () => {
  const out = [], seen = new Set(), wait = () => new Promise(r => requestAnimationFrame(() => r())), bars = '.top,.tabs,#v2pvb,#fbk,#svk,.cbar';
  let n = 0; const H = Math.min(document.documentElement.scrollHeight, 9000);
  for (let y = 0; y < H; y += 500) {
    scrollTo(0, y); await wait();
    for (const e of document.querySelectorAll('a[href],button,select,input')) {
      if (seen.has(e)) continue; const r = e.getClientRects()[0] || e.getBoundingClientRect(), x = r.x + r.width / 2, m = r.y + r.height / 2;
      if (r.width < 2 || r.height < 2 || x < 1 || x > innerWidth - 1 || m < 80 || m > innerHeight - 170 || !e.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }) || e.closest('[inert],[aria-hidden=true]')) continue;
      const cut = e.parentElement.getBoundingClientRect(); if (getComputedStyle(e.parentElement).overflowX === 'hidden' && x > cut.right) continue; // cut off by '…', so it can't be seen either
      const h = document.elementFromPoint(x, m); seen.add(e); n++;
      if (h && (e.contains(h) || h.contains(e) && e.closest('label') || h.closest(bars))) continue;
      out.push((e.id || e.className || e.textContent.trim()).slice(0, 40) + ' under ' + (h ? h.tagName + '#' + h.id + '.' + h.className : 'nothing'));
    }
  }
  for (const e of document.querySelectorAll('.tabs a,#v2pvb button')) { const r = e.getBoundingClientRect(), h = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); n++; if (!e.contains(h)) out.push('bar: ' + e.textContent + ' under ' + (h && h.tagName + '#' + h.id)) }
  scrollTo(0, 0); return { n, out };
});
/* every layer that floats over the page while nothing is open */
const floating = p => p.evaluate(() => [...document.querySelectorAll('body *')].map(e => [e, getComputedStyle(e), e.getBoundingClientRect()])
  .filter(([e, s, r]) => s.position === 'fixed' && s.display !== 'none' && r.width * r.height > 0)
  .map(([e, s, r]) => ({ id: e.id || e.className, z: s.zIndex, display: s.display, visibility: s.visibility, events: s.pointerEvents, box: [r.x, r.y, r.width, r.height].map(Math.round).join(' '), big: r.width * r.height > innerWidth * innerHeight * .4 && s.pointerEvents !== 'none' && s.visibility !== 'hidden' })));

(async () => {
  const b = await webkit.launch(); let cookie = '';
  if (PASS) {
    const post = f => fetch(URL0 + '/__preview', { method: 'POST', redirect: 'manual', body: new URLSearchParams({ p: f }) });
    const no = await post('not the passphrase'), yes = await post(PASS); cookie = ((yes.headers.get('set-cookie') || '').match(/torch_preview=([^;]+)/) || [])[1];
    check('lock: wrong passphrase refused', no.status === 401); check('lock: right passphrase opens', yes.status === 303 && !!cookie);
    const get = (f, ck) => fetch(URL0 + f, { headers: ck ? { cookie: 'torch_preview=' + ck } : {} }).then(r => r.status);
    for (const f of ['/', '/d/core.json', '/v2/shell.js', '/v2/shell.css', '/v2/preview.js']) check('lock: ' + f, await get(f) === 401 && await get(f, 'x'.repeat(64)) === 401 && await get(f, cookie) === 200);
  }
  const jobs = [async () => {
    const p = await open(b, cookie); await ready(p); await p.waitForSelector('#v2pvb button'); await p.waitForTimeout(700);
    const st = () => p.evaluate(() => ({ h: location.hash, v: TX.st.v, d: (document.querySelector('#v2dlg') || {}).className || '' }));
    let s, F = await floating(p); F.forEach(f => console.log('      layer', JSON.stringify(f)));
    check('Home: no large layer over the page', !F.some(f => f.big));
    let c = await covered(p); check(`Home: ${c.n} links and buttons, none covered`, c.n > 40 && !c.out.length, c.out.slice(0, 5).join(' | '));
    await tap(p, '#hxtop .hx-t5 li a'); s = await st(); check('tap a Home song opens it', s.v === 'song' && /^#song-/.test(s.h), s.h);
    for (const [t, v] of [['home', 'home'], ['songs', 'songs'], ['feed', 'feed']]) { await tap(p, `.tabs a[data-t="${t}"]`); s = await st(); check('tap tab ' + t, s.v === v, s.h) }
    await tap(p, '.tabs a[data-t="songs"]');
    const close = async n => { await tap(p, '#v2dlg .x'); await p.waitForFunction(() => !document.querySelector('dialog'), null, { timeout: 2000 }).catch(() => {}); const o = await p.evaluate(() => [!!document.querySelector('dialog'), document.elementFromPoint(180, 420).closest('#view,main') !== null]); check(n + ' closes and leaves nothing behind', !o[0] && o[1], o.join()) };
    await tap(p, '#tsearch'); s = await st(); check('tap Search tab opens search', /spot/.test(s.d)); await p.keyboard.press('Escape'); await p.waitForTimeout(200);
    if (await p.evaluate(() => !!document.querySelector('#v2dlg'))) await p.evaluate(() => document.querySelector('#v2dlg').close());
    await tap(p, '#tmore'); s = await st(); check('tap Explore opens the sheet', /sheet/.test(s.d)); await close('Explore');
    await tap(p, '[data-filters]'); s = await st(); check('tap Filters opens the drawer', /drawer/.test(s.d)); await close('Filters');
    await tap(p, '.clist li:nth-child(4) .thumb'); await p.waitForSelector('dialog.peek[open]', { timeout: 3000 }).catch(() => {}); s = await st(); /* its code loads on the first tap */ check('tap a chart row opens Quick-Peek', !!s.d);
    await p.waitForSelector('.peek .pka a'); await p.evaluate(() => Promise.all(document.querySelector('.peek').getAnimations().map(a => a.finished))); s = await p.evaluate(() => [...document.querySelectorAll('.peek .x,.peek .pka .v2btn')].map(x => { const r = x.getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight && x.contains(document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2)) }));
    { const q = await p.evaluate(() => { const d = document.querySelector('.peek'), r = d.getBoundingClientRect(), at = f => { const h = document.elementFromPoint(r.x + r.width / 2, r.y + r.height * f); return !!h && d.contains(h) }; const c = document.querySelector('.peek .pks'), k = getComputedStyle(d);
        return { top: Math.round(r.top), h: Math.round(r.height), body: Math.round(c.getBoundingClientRect().height), on: [.1, .5, .9].every(at), seen: r.height >= 300 && r.top >= 0 && r.bottom <= innerHeight + 1 && c.getBoundingClientRect().height >= 200 && k.opacity === '1',
          /* some iPhones give a flex child with a zero basis no height when the sheet is as tall as its content; newer test engines do not show it */
          zero: [d, ...d.querySelectorAll('*')].filter(e => getComputedStyle(e).flexDirection === 'column' && /flex/.test(getComputedStyle(e).display)).some(e => [...e.children].some(x => /^0/.test(getComputedStyle(x).flexBasis))) } });
      check('Quick-Peek: visible and on top of the page', q.seen && q.on && !q.zero, JSON.stringify(q)); }
    check('Quick-Peek: close and all three buttons on screen', s.length === 4 && s.every(Boolean), s.join()); await close('Quick-Peek');
    await tap(p, '.clist li:nth-child(2) [data-star]'); check('tap a star saves the song', await p.evaluate(() => document.querySelector('.clist li:nth-child(2) [data-star]').getAttribute('aria-pressed') === 'true'));
    c = await covered(p); check(`Hot 100: ${c.n} links and buttons, none covered`, c.n > 40 && !c.out.length, c.out.slice(0, 5).join(' | '));
    await tap(p, '.clist li:nth-child(3) .t>a'); s = await st(); check('tap a chart song opens it', s.v === 'song', s.h);
    await p.evaluate(() => { location.hash = '#archive' }); await p.waitForSelector('#adl .adc', { timeout: 6000 }).catch(() => {});
    { const count = () => p.evaluate(() => document.querySelectorAll('#adl .adc').length), was = await count(); if (await p.evaluate(() => !!document.querySelector('#adl [data-more]'))) await tap(p, '#adl [data-more]'); const now = await count(); check('Archive Drop: Show More adds pieces', was > 0 && (now > was || was < 24), was + ' to ' + now); }
    /* Podcasts: free for everyone, nothing from YouTube before a tap, and the player really on screen */
    await p.evaluate(() => { location.hash = '#podcasts' }); await p.waitForSelector('.pce [data-ep]', { timeout: 8000 }).catch(() => {}); await p.waitForSelector('.pcr li', { timeout: 8000 }).catch(() => {});
    { const was = await p.evaluate(() => [document.querySelectorAll('.pce').length, document.querySelectorAll('iframe').length, document.querySelectorAll('#view [data-lock],#view .v2teaser').length, document.documentElement.scrollWidth - innerWidth]);
      check('Podcasts: videos shown, no player loaded, no locks, no sideways scroll', was[0] > 3 && !was[1] && !was[2] && was[3] <= 0, was.join());
      /* measure once the sheet has finished sliding in */
      const still = async () => { await p.waitForSelector('.podp', { timeout: 4000 }).catch(() => {}); let was = ''; for (let i = 0; i < 25; i++) { await p.waitForTimeout(80); const at = JSON.stringify(await p.locator('.podp').boundingBox({ timeout: 1000 }).catch(() => null)); if (at === was) break; was = at; } };
      const seen = sel => p.evaluate(sel => { const d = document.querySelector('.podp'); if (!d) return { ok: false }; const r = d.getBoundingClientRect(), hit = q => { const x = d.querySelector(q); if (!x) return false; const b = x.getBoundingClientRect(), h = document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2); return b.height > 20 && b.top >= 0 && b.bottom <= innerHeight && !!h && (x === h || x.contains(h)) }; const X = d.querySelector('.x').getBoundingClientRect(), f = d.querySelector('.fr'), o = f && f.getBoundingClientRect();
        return { ok: r.height >= 300 && r.top >= 0 && r.bottom <= innerHeight + 1 && hit('.x') && hit(sel) && !(o && X.bottom > o.top && X.top < o.bottom), h: Math.round(r.height), top: Math.round(r.top), x: hit('.x'), hit: hit(sel) } }, sel);
      await tap(p, '.pce [data-ep]'); await still(); let q = await seen('.fr iframe'); check('Podcasts: tap a video opens the player on screen, close button clear of it', q.ok, JSON.stringify(q)); await close('Podcast player');
      check('Podcasts: closing stops the video', await p.evaluate(() => !document.querySelector('iframe')));
      await tap(p, '[data-f="artist"]'); check('Podcasts: Artist Podcasts filter', await p.evaluate(() => document.querySelector('[data-f="artist"]').getAttribute('aria-pressed') === 'true' && [...document.querySelectorAll('.pce')].every(x => x.querySelector('.pca a') || /JoshMonday/.test(x.textContent))));
      await tap(p, '#pca [data-aud]'); await p.waitForSelector('.podp [data-ai]', { timeout: 4000 }).catch(() => {}); await still(); q = await seen('[data-ai]'); check('Podcasts: tap an audio show opens its episodes', q.ok, JSON.stringify(q));
      check('Podcasts: the newest episode is ready when the window opens', await p.evaluate(() => /^https:/.test(document.querySelector('.podp audio').src) && !!document.querySelector('.podp li:first-child [data-ai][aria-current=true]')));
      /* outside hosts are blocked in this test, so the player must say so instead of sitting at 0:00 */
      await tap(p, '.podp li:nth-child(2) [data-ai]'); await p.waitForTimeout(400); check('Podcasts: tap an episode picks it, and a file that fails says so', await p.evaluate(() => !!document.querySelector('.podp li:nth-child(2) [aria-current=true]') && document.querySelector('.podp audio').offsetHeight === 0 && !!document.querySelector('#podnow a[href^="https:"]'))); await close('Audio show');
      await tap(p, '[data-f="all"]'); await tap(p, '.pce .pca a'); s = await st(); check('Podcasts: tap an artist opens the profile', s.v === 'artist', s.h); }
    await tap(p, '#v2pvb [data-pm]'); check('tap the Preview pill opens the bar', await p.evaluate(() => document.querySelector('#v2pvb').dataset.min === '0'));
    for (const [i, n] of [[1, 'Torchbearer'], [3, 'Team'], [2, 'Pro']]) { await tap(p, `#v2pvb [data-pf="${i}"]`); check(`tap ${n} in the preview bar`, await p.evaluate(() => V2.tier()) === i) }
    /* the bar must keep the same buttons while its speed readings change (a swap mid-tap makes iPhones drop the tap) */
    check('Preview bar keeps its buttons while readings update', await p.evaluate(async () => { const x = document.querySelector('#v2pvb [data-pm]'); await new Promise(r => setTimeout(r, 3400)); return x.isConnected }));
    /* Songwriter Studio is parked (V2.STUDIO): nothing on the plans page, no page behind its address */
    if (!await p.evaluate(() => V2.STUDIO)) { await p.evaluate(() => { document.querySelector('#v2pvb [data-pm]').click(); location.hash = '#pro' }); await p.waitForSelector('.ptg', { timeout: 8000 }).catch(() => {}); const a = await p.innerText('#view'); await p.evaluate(() => { location.hash = '#studio' }); await p.waitForTimeout(800); const b2 = await p.innerText('#view'); check('Studio is off: not on the plans page, no page of its own', /Go Pro|Pro/.test(a) && !/songwriter|draft vault/i.test(a + b2)) } else {
    /* Songwriter Studio, as Pro: a verse becomes a draft, the sample song gets its v1 to v2 scorecard, nothing scrolls sideways */
    await p.evaluate(() => { document.querySelector('#v2pvb [data-pm]').click(); location.hash = '#studio' }); await p.waitForSelector('[data-dv]', { timeout: 8000 }).catch(() => {}); await tap(p, '[data-dv]'); await p.waitForSelector('.stly', { timeout: 6000 }).catch(() => {});
    check('Studio: Start Draft fills in the verse', /\d:\d/.test(await p.inputValue('[name=target_scripture]')) && /never changes TORCH chart scores/.test(await p.innerText('.stpv')));
    await tap(p, '[data-t=vault].cp2'); await p.waitForSelector('[data-sample]', { timeout: 6000 }).catch(() => {}); await tap(p, '[data-sample]'); await p.waitForSelector('[data-cm]', { timeout: 6000 }).catch(() => {}); await tap(p, '[data-cm]'); await p.waitForSelector('.stcm', { timeout: 6000 }).catch(() => {});
    check('Studio: versions compare with a score change', await p.evaluate(() => /→ \d+[+−±]\d/.test(document.querySelector('.stsc').textContent) && document.documentElement.scrollWidth <= innerWidth)); }
    check('no script errors or missing files', !p.errors.length, p.errors.slice(0, 4).join(' | '));
  }, async () => {
    const once = rx => (u, seen) => rx.test(u) && !seen[rx] && (seen[rx] = 1);
    for (const [n, rx] of [['chart data', /core\.json/], ['shell.js', /shell\.js/]]) { const p = await open(b, cookie, { block: once(rx) }); await ready(p); await tap(p, '.tabs a[data-t="songs"]'); check(n + ' fails once: page recovers and taps work', await p.evaluate(() => TX.st.v === 'songs' && !!document.querySelector('.clist li'))) }
    const p = await open(b, cookie, { block: u => /core\.json/.test(u) }); await p.waitForSelector('#bootfail', { timeout: 9000 }); check('chart data never arrives: a Reload message shows', true);
    const q = await open(b, cookie, { block: u => /shell\.js/.test(u) }); await q.waitForFunction(() => window.TX && TX.D, null, { timeout: 12000 }); await tap(q, '.tabs a[data-t="songs"]'); check('shell.js never arrives: links still work', await q.evaluate(() => TX.st.v === 'songs'));
  }];
  await Promise.all(jobs.map(j => j().catch(e => check('test ran to the end', false, e.message.split('\n')[0]))));
  await b.close(); console.log(bad ? bad + ' failed' : 'all passed'); process.exit(bad ? 1 : 0);
})();
