/* Share pictures (1200x630) for Magazine stories without a photo: site/img/mag/<story id>-card.png, navy and flame, drawn from the
   story's own numbers. Link previews need a real image file, so run this after adding a story and commit the result:
   node scripts/mag_cards.js   (needs Playwright: PW=/path/to/node_modules/playwright) */
const { chromium } = require(process.env.PW || 'playwright'), fs = require('fs'), path = require('path'), { pathToFileURL } = require('url');
const SITE = path.join(__dirname, '../site'), OUT = path.join(SITE, 'img/mag'), esc = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');
const b64 = f => fs.readFileSync(path.join(SITE, f)).toString('base64');
(async () => {
  const src = fs.readFileSync(path.join(SITE, 'v2/stories.js'), 'utf8'), { default: { list } } = await import('data:text/javascript;base64,' + Buffer.from(src).toString('base64'));
  fs.mkdirSync(OUT, { recursive: true }); const b = await chromium.launch(process.env.CHROME ? { executablePath: process.env.CHROME } : {}), p = await b.newPage({ viewport: { width: 1200, height: 630 } });
  for (const s of list.filter(s => !s.hero_image)) {
    const v = (s.body.find(x => x.bars) || { bars: [] }).bars.map(x => x[1]), m = Math.max(...v, 1);
    await p.setContent(`<style>@font-face{font-family:B;font-weight:500 800;font-stretch:75% 100%;src:url(data:font/woff2;base64,${b64('v2/fonts/bricolage-grotesque-500-800-latin.woff2')})}
      body{margin:0;width:1200px;height:630px;overflow:hidden;position:relative;color:#F8FAFC;font-family:B;background:radial-gradient(circle at 15% 100%,rgba(255,51,102,.4),transparent 60%),#0F172A}
      .b{position:absolute;inset:auto 0 0 0;height:262px;display:flex;align-items:end;gap:14px;padding:0 56px;opacity:.5}.b i{flex:1;border-radius:6px 6px 0 0;background:linear-gradient(0deg,rgba(255,51,102,.25),#FF6600 55%,#FFB800)}
      img{position:absolute;left:56px;top:44px;height:60px}h1{position:absolute;left:56px;right:470px;top:150px;margin:0;font-size:62px;line-height:1.02;font-stretch:75%;text-transform:uppercase;text-wrap:balance}
      b{position:absolute;right:56px;top:36px;font-size:210px;line-height:1;font-stretch:75%;font-weight:800;color:#FFB800}</style>
      <div class="b">${v.map(x => `<i style="height:${Math.max(3, x / m * 100)}%"></i>`).join('')}</div><img src="data:image/svg+xml;base64,${b64('brand/torch-logo-white.svg')}"><h1>${esc(s.t)}</h1><b>${esc(s.hero[0])}</b>`);
    await p.evaluate(() => document.fonts.ready); await p.screenshot({ path: path.join(OUT, s.id + '-card.png') }); console.log(s.id + '-card.png');
  }
  await b.close();
})();
