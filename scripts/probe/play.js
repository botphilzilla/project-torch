const {chromium}=require(process.env.PW),fs=require('fs');
(async()=>{const b=await chromium.launch({channel:'chrome',args:['--autoplay-policy=no-user-gesture-required']});
const A=JSON.parse(fs.readFileSync('site/pod/audio.json')).shows.filter(s=>s.eps.length),V=JSON.parse(fs.readFileSync('site/pod/shows.json')).eps;
const pg=await b.newPage();await pg.goto('http://localhost:8130/ui.txt');
const r=await pg.evaluate(async L=>Promise.all(L.map(([k,u])=>new Promise(z=>{const a=new Audio();a.muted=true;a.src=u;const t=setTimeout(()=>z([k,'TIMEOUT',a.readyState]),40000);a.ontimeupdate=()=>{if(a.currentTime>.5){clearTimeout(t);a.pause();z([k,'plays'])}};a.onerror=()=>{clearTimeout(t);z([k,'ERROR',a.error.code+' '+a.error.message])};a.play().catch(()=>{})}))),A.map(s=>[s.k,s.eps[0][3]]));
r.forEach(x=>console.log('audio',x.join(' ')));
/* the real page and its own player */
const p=await b.newPage();await p.goto('http://localhost:8130/#podcasts');await p.waitForSelector('#pca [data-aud]',{timeout:30000});
await p.click('#pca [data-aud]');await p.waitForSelector('[data-ai]');await p.click('[data-ai]');await p.waitForTimeout(8000);
console.log('page player',await p.evaluate(()=>{const a=document.querySelector('.podp audio');return JSON.stringify({t:a.currentTime,err:a.error&&a.error.message,now:document.querySelector('#podnow').textContent})}));
for(const h of['www.youtube.com','www.youtube-nocookie.com']){const q=await b.newPage();await q.route('**/yt-probe',x=>x.fulfill({contentType:'text/html',body:`<iframe width=640 height=360 allow="autoplay" referrerpolicy="strict-origin-when-cross-origin" src="https://${h}/embed/${V[0][0]}?autoplay=1&mute=1&origin=http://localhost:8130"></iframe>`}));await q.goto('http://localhost:8130/yt-probe');await q.waitForTimeout(9000);const f=q.frames()[1];console.log('yt',h,f&&f.url().slice(0,60),f&&await f.evaluate(()=>{const v=document.querySelector('video');return JSON.stringify({t:v&&v.currentTime,txt:document.body.innerText.slice(0,160)})}).catch(e=>e.message))}
await b.close()})().catch(e=>{console.log('FAIL',e.message);process.exit(1)});
