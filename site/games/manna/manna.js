/* Manna Catch (Dec 22 redesign): an original TORCH game. Exodus 16: gather the bread from heaven for six days, rest on the seventh.
   Art is 3D-modeled for TORCH and rendered to sprites. Points match the first version: manna 10, golden quail 50, three stones end it.
   MannaCatch.mount(el,{base,onEnd(score,slot),onBoard()}) */
(()=>{'use strict';
const W=360,DAY=12000,REST=6500,CAP=20000,ATL=/*ATLAS*/{"eli":{"f":"eli.webp","x":0,"y":0,"w":256,"h":304,"c":6,"n":24,"W":1536},"tirzah":{"f":"tirzah.webp","x":0,"y":0,"w":256,"h":304,"c":6,"n":24,"W":1536},"manna":{"f":"items.webp","x":0,"y":0,"w":112,"h":112,"c":14,"n":16,"W":1568},"rocka":{"f":"items.webp","x":0,"y":224,"w":112,"h":112,"c":14,"n":14,"W":1568},"rockb":{"f":"items.webp","x":0,"y":336,"w":112,"h":112,"c":14,"n":14,"W":1568},"quail":{"f":"items.webp","x":0,"y":448,"w":144,"h":144,"c":8,"n":8,"W":1568},"jar":{"f":"items.webp","x":0,"y":592,"w":160,"h":160,"c":8,"n":8,"W":1568},"basket":{"f":"items.webp","x":0,"y":752,"w":200,"h":150,"c":5,"n":5,"W":1568},"heart":{"f":"items.webp","x":1000,"y":752,"w":96,"h":96,"c":2,"n":2,"W":1568},"star":{"f":"items.webp","x":1192,"y":752,"w":200,"h":200,"c":1,"n":1,"W":1568},"staroff":{"f":"items.webp","x":0,"y":952,"w":200,"h":200,"c":1,"n":1,"W":1568},"cloud":{"f":"items.webp","x":200,"y":952,"w":384,"h":192,"c":3,"n":3,"W":1568}}/*END*/,LAND=/*LAND*/{"fires":[["torch",0.08,0.6225,1.0,0.0705],["torch",0.92,0.6229,1.0,0.0706],["camp",0.5882,0.7078,1.15,0.0524]],"kid":{"eli":[[0,1.92],[0,1.933],[0,1.938],[0,1.933],[0,1.92],[0,1.907],[0,1.902],[0,1.907],[0.209,1.895],[0.209,1.94],[0.209,1.967],[0.209,1.967],[0.209,1.94],[0.209,1.895],[0.209,1.94],[0.209,1.967],[0.209,1.967],[0.209,1.94],[0,1.918],[0,2.048],[0,2.128],[0,2.128],[0,2.048],[0,1.906]],"tirzah":[[0,1.92],[0,1.933],[0,1.938],[0,1.933],[0,1.92],[0,1.907],[0,1.902],[0,1.907],[0.209,1.895],[0.209,1.94],[0.209,1.967],[0.209,1.967],[0.209,1.94],[0.209,1.895],[0.209,1.94],[0.209,1.967],[0.209,1.967],[0.209,1.94],[0,1.918],[0,2.048],[0,2.128],[0,2.128],[0,2.048],[0,1.906]]}}/*END*/;
const MOODS=['dawn','day','dusk','night'];
const SKY={dawn:['#5b6fd6','#b48ade','#ffab9a','#ffdf9e'],day:['#1583e6','#41b2f7','#92dcfb','#e6f8ee'],dusk:['#4a2a94','#b13b93','#ff6a55','#ffc061'],night:['#070b35','#141a5e','#33308c','#7a4a9c']};
const TINT={dawn:'#ffc6bd',day:'#ffffff',dusk:'#ff9a86',night:'#4a51a8'};
const R=(a,b)=>a+Math.random()*(b-a),clamp=(v,a,b)=>v<a?a:v>b?b:v,ease=t=>t*t*(3-2*t),fmt=n=>Math.round(n).toLocaleString('en-US');
const cv=(w,h)=>{const c=document.createElement('canvas');c.width=w;c.height=h;return c};
const store=(k,v)=>{try{if(v===undefined)return localStorage.getItem(k);localStorage.setItem(k,v)}catch(_){}return null};
const ICON={pause:'<path d="M5 3h5v18H5zM14 3h5v18h-5z"/>',on:'<path d="M3 9v6h4l6 5V4L7 9zM16 8q3 4 0 8l1.6 1.4q4.600-5.400 0-10.800z"/>',off:'<path d="M3 9v6h4l6 5V4L7 9zM15.500 9.500l1.500-1.500 5 6.500-1.500 1.500zM20.500 8L22 9.500 17 16l-1.500-1.500z"/>',x:'<path d="M5 3l7 7 7-7 2 2-7 7 7 7-2 2-7-7-7 7-2-2 7-7-7-7z"/>'};
const svg=k=>`<svg viewBox="0 0 24 24" aria-hidden="true">${ICON[k]}</svg>`;

/* ---------- sound: everything is played by the browser, no audio files ---------- */
const Snd={c:null,mute:store('torch-manna-mute')==='1',m:null,
  up(){try{if(!this.c){this.c=new (window.AudioContext||window.webkitAudioContext)();this.g=this.c.createGain();this.g.gain.value=this.mute?0:.5;this.g.connect(this.c.destination)}if(this.c.state!=='running')this.c.resume()}catch(_){}},
  set(m){this.mute=m;store('torch-manna-mute',m?'1':'0');if(this.g)this.g.gain.value=m?0:.5},
  n(f,t,d,v,type,slide){if(!this.c)return;const c=this.c,o=c.createOscillator(),g=c.createGain(),s=c.currentTime+t;o.type=type||'sine';o.frequency.setValueAtTime(f,s);if(slide)o.frequency.exponentialRampToValueAtTime(slide,s+d);g.gain.setValueAtTime(0,s);g.gain.linearRampToValueAtTime(v,s+.008);g.gain.exponentialRampToValueAtTime(.0008,s+d);o.connect(g);g.connect(this.g);o.start(s);o.stop(s+d+.02)},
  pluck(f,t,v){this.n(f,t,.42,v,'triangle');this.n(f*2,t,.18,v*.4,'sine')},
  noise(d,v,fr){if(!this.c)return;const c=this.c,b=c.createBuffer(1,c.sampleRate*d,c.sampleRate),a=b.getChannelData(0);for(let i=0;i<a.length;i++)a[i]=(Math.random()*2-1)*(1-i/a.length)**2;const s=c.createBufferSource(),f=c.createBiquadFilter(),g=c.createGain();f.type='lowpass';f.frequency.value=fr;g.gain.value=v;s.buffer=b;s.connect(f);f.connect(g);g.connect(this.g);s.start()},
  // D minor pentatonic
  S:[293.7,349.2,392,440,523.3,587.3,698.5,784,880,1046.5],
  manna(k){this.pluck(this.S[Math.min(9,k%14>9?13-k%14:k%14)],0,.22)},
  quail(){[784,1046.5,1318.500,1568].forEach((f,i)=>this.pluck(f,i*.06,.2))},
  jar(){for(let i=0;i<8;i++)this.pluck(this.S[i+2]||1175,i*.045,.17)},
  hit(){this.noise(.28,.9,700);this.n(150,0,.3,.6,'sine',46)},
  day(){[392,523.3,784].forEach((f,i)=>this.pluck(f,i*.11,.2))},
  rest(){[293.7,392,440,587.3,784].forEach((f,i)=>{this.pluck(f,i*.16,.2);this.n(f/2,i*.16,1.400,.08,'sine')})},
  over(){[587.3,440,392,293.7].forEach((f,i)=>this.pluck(f,i*.17,.22))},
  star(i){this.pluck([587.3,784,1175][i],0,.26)},
  // a gentle two-bar loop, scheduled a little ahead
  play(){if(this.m||!this.c)return;let i=0,at=this.c.currentTime+.1;const L=[5,0,3,4, 5,0,6,5, 4,0,3,1, 3,0,0,0, 5,0,3,4, 5,0,7,6, 5,4,3,4, 5,0,0,0],B=[146.8,0,220,0, 146.8,0,220,0, 116.5,0,174.600,0, 130.8,0,196,0];
    this.m=setInterval(()=>{if(!this.c||this.c.state!=='running'){at=this.c?this.c.currentTime+.1:0;return}while(at<this.c.currentTime+.35){const t=Math.max(0,at-this.c.currentTime),k=L[i%32];if(k)this.pluck(this.S[k-1],t,.055);const b=B[i%16];if(b)this.n(b,t,.5,.13,'triangle');if(i%2===0)this.n(i%4?95:70,t,.09,.12,'sine',45);i++;at+=.205}},120)},
  stop(){clearInterval(this.m);this.m=null}};

const IMG={};
function load(base,step){const L=['eli.webp','tirzah.webp','items.webp','logo.webp',...MOODS.map(m=>`land-${m}.webp`)];let n=0;
  const one=f=>IMG[f]?Promise.resolve():new Promise((ok,no)=>{const i=new Image();i.onload=()=>{IMG[f]=i;step(++n/L.length);ok()};i.onerror=()=>no(new Error(f));i.src=base+f});
  return Promise.all([...L.map(one),document.fonts?Promise.race([document.fonts.load('30px "Lilita One"'),new Promise(r=>setTimeout(r,1500))]).catch(()=>{}):0])}

function mount(host,opt){
  const base=opt.base||'games/manna/',root=document.createElement('div');root.className='mg';host.appendChild(root);
  root.innerHTML='<canvas aria-label="Manna Catch game. Drag, or use the left and right arrow keys, to move."></canvas><div class="mg-ui"><div class="mg-load"><div><i></i></div></div></div>';
  const c=root.querySelector('canvas'),x=c.getContext('2d'),ui=root.querySelector('.mg-ui'),calm=window.matchMedia&&matchMedia('(prefers-reduced-motion:reduce)').matches;
  let H=640,K=1,mode='load',who=store('torch-manna-who')==='tirzah'?'tirzah':'eli',clock=0,last=0,raf=0,dead=false,cache={},G=null,full=false;
  const spr=(name,i,X,Y,w,rot,al)=>{const a=ATL[name],col=i%a.c,row=(i/a.c)|0,h=w*a.h/a.w,im=IMG[a.f];if(al!==undefined)x.globalAlpha=al;if(rot){x.save();x.translate(X,Y);x.rotate(rot);x.drawImage(im,a.x+col*a.w,a.y+row*a.h,a.w,a.h,-w/2,-h/2,w,h);x.restore()}else x.drawImage(im,a.x+col*a.w,a.y+row*a.h,a.w,a.h,X-w/2,Y-h/2,w,h);if(al!==undefined)x.globalAlpha=1};
  // a sprite as a CSS background for icons in the panels
  const ico=(name,i,px)=>{const a=ATL[name],s=px/a.w;return `background-image:url(${base}${a.f});background-size:${a.W*s}px auto;background-position:${-(a.x+(i%a.c)*a.w)*s}px ${-(a.y+((i/a.c)|0)*a.h)*s}px`};
  const glow=(col,n=128)=>{const g=cv(n,n),q=g.getContext('2d'),r=q.createRadialGradient(n/2,n/2,0,n/2,n/2,n/2);r.addColorStop(0,col+'ff');r.addColorStop(.25,col+'99');r.addColorStop(.6,col+'22');r.addColorStop(1,col+'00');q.fillStyle=r;q.fillRect(0,0,n,n);return g};
  const puff=(cols,seed)=>{const g=cv(128,128),q=g.getContext('2d');let s=seed;const rn=()=>(s=(s*16807)%2147483647)/2147483647;for(let i=0;i<46;i++){const a=rn()*6.3,d=rn()**.7*34,r=10+rn()*18,X=64+Math.cos(a)*d,Y=64+Math.sin(a)*d,c1=cols[(rn()*cols.length)|0],r1=q.createRadialGradient(X,Y,0,X,Y,r);r1.addColorStop(0,c1+'55');r1.addColorStop(1,c1+'00');q.fillStyle=r1;q.fillRect(0,0,128,128)}return g};
  const FXI={gold:glow('#ffd35a'),white:glow('#fff6dc'),red:glow('#ff3b52'),fire:glow('#ff8a2a'),cl:[1,2,3].map(i=>puff(['#ffffff','#fff1dc','#cfd6f7','#ffe3c4'],i*77)),fl:[1,2,3].map(i=>puff(['#ff6a1a','#ffb02e','#ff3f1a','#ffe08a'],i*91))};
  const star4=(()=>{const g=cv(64,64),q=g.getContext('2d');q.fillStyle='#fff';q.beginPath();for(let i=0;i<8;i++){const r=i%2?5:31,a=i*Math.PI/4;q.lineTo(32+Math.cos(a)*r,32+Math.sin(a)*r)}q.fill();return g})();
  const rays=(()=>{const g=cv(360,480),q=g.getContext('2d');for(let i=0;i<9;i++)for(let e=0;e<5;e++){const a=-.62+i*.155+(i%2?.03:0),w=(i%2?.03:.058)*(1-e*.19),r=q.createLinearGradient(0,0,0,480);r.addColorStop(0,'rgba(255,240,190,.13)');r.addColorStop(1,'rgba(255,220,150,0)');q.fillStyle=r;q.beginPath();q.moveTo(180,-40);q.lineTo(180+Math.sin(a-w)*620,-40+Math.cos(a-w)*620);q.lineTo(180+Math.sin(a+w)*620,-40+Math.cos(a+w)*620);q.fill()}return g})();
  const stars=Array.from({length:70},()=>({x:R(0,W),y:R(0,.6)**1.2,r:R(2,7),p:R(0,6.300)}));
  const clouds=[[.1,.13,150,.0050],[.62,.23,120,.0036],[.95,.08,180,.0062],[.4,.33,90,.0025]].map(([a,y,w,v],i)=>({x:a*W,y,w,v,i:i%3}));
  const txt={};// score pops are drawn once and reused
  const word=(s,size,col)=>{const k=s+size+col;if(txt[k])return txt[k];const g=cv(10,10);let q=g.getContext('2d');const f=`${size*2}px "Lilita One",system-ui`;q.font=f;g.width=Math.ceil(q.measureText(s).width+size);g.height=size*3;q=g.getContext('2d');q.font=f;q.textBaseline='middle';q.lineJoin='round';q.lineWidth=size*.42;q.strokeStyle='#5a1650';q.strokeText(s,size/2,size*1.55);q.lineWidth=size*.3;q.strokeText(s,size/2,size*1.43);q.fillStyle=col;q.fillText(s,size/2,size*1.43);return txt[k]=g};

  function size(){const r=root.getBoundingClientRect();if(!r.width)return;const ch=r.height,cw=r.width;const d=Math.min(2,window.devicePixelRatio||1);
    // keep a tall playfield: on wide screens the world is centered and the scene fills the sides
    H=clamp(W*ch/cw,600,820);K=ch/H*d;const w=Math.round(cw*d),h=Math.round(ch*d);if(c.width!==w||c.height!==h){c.width=w;c.height=h;cache={}}size.ox=(w/K-W)/2;size.w=w/K}
  const land=m=>{if(cache[m])return cache[m];const im=IMG[`land-${m}.webp`],g=cv(c.width,c.height),q=g.getContext('2d'),t=sceneBox();q.imageSmoothingQuality='high';q.drawImage(im,(t.x+size.ox)*K,t.y*K,t.w*K,t.h*K);
    // soft edge shade keeps the eye on the play area
    const e=q.createLinearGradient(0,g.height*.8,0,g.height);e.addColorStop(0,'rgba(60,10,60,0)');e.addColorStop(1,'rgba(60,10,60,.34)');q.globalCompositeOperation='source-atop';q.fillStyle=e;q.fillRect(0,0,g.width,g.height);return cache[m]=g};
  const sceneBox=()=>{const w=Math.max(size.w,H*864/1872),h=w*1872/864;return{w,h,x:W/2-w/2,y:Math.min(0,H-h)+(size.w>W*1.1?(h-H)*.12:0)}};
  const sky=m=>{const k='s'+m;if(cache[k])return cache[k];const g=cv(8,256),q=g.getContext('2d'),r=q.createLinearGradient(0,0,0,256);SKY[m].forEach((s,i)=>r.addColorStop([0,.3,.55,.72][i],s));q.fillStyle=r;q.fillRect(0,0,8,256);return cache[k]=g};
  const cloudT=(i,m)=>{const k='c'+i+m;if(cache[k])return cache[k];const a=ATL.cloud,g=cv(a.w,a.h),q=g.getContext('2d');q.drawImage(IMG[a.f],a.x+i*a.w,a.y,a.w,a.h,0,0,a.w,a.h);q.globalCompositeOperation='source-atop';q.globalAlpha=m==='night'?.75:.5;q.fillStyle=TINT[m];if(m!=='day')q.fillRect(0,0,a.w,a.h);return cache[k]=g};
  // time of day: 0 dawn, 1 day, 2 dusk, 3 night (then dawn again); returns the two moods and the blend
  const mood=()=>{let t=0;if(G){if(G.rest>0)t=.45;else{const u=G.dt/DAY;t=u<.12?0:u<.3?ease((u-.12)/.18):u<.55?1:u<.7?1+ease((u-.55)/.15):u<.8?2:u<.92?2+ease((u-.8)/.12):3+ease((u-.92)/.08)}}const i=Math.floor(t)%4;return[MOODS[i],MOODS[(i+1)%4],t-Math.floor(t)]};
  function scene(){const [a,b,f]=mood(),t=sceneBox(),L=-size.ox,FW=size.w,wt=m=>(a===m?1-f:0)+(b===m?f:0),dark=wt('night'),fire=dark+wt('dusk')*.75;
    x.drawImage(sky(a),L,0,FW,H);if(f>0){x.globalAlpha=f;x.drawImage(sky(b),L,0,FW,H);x.globalAlpha=1}
    const st=dark+wt('dawn')*.25;if(st>.02){for(const s of stars){x.globalAlpha=st*(.45+.55*Math.sin(clock/600+s.p));x.drawImage(star4,L+s.x/W*FW-s.r/2,s.y*H,s.r,s.r)}x.globalAlpha=1}
    for(const k of clouds){const X=((k.x+clock*k.v)%(FW+220))-150+L;x.globalAlpha=.92*(1-dark*.45);x.drawImage(cloudT(k.i,a),X,k.y*H-20,k.w,k.w/2);if(f>0){x.globalAlpha*=f;x.drawImage(cloudT(k.i,b),X,k.y*H-20,k.w,k.w/2)}}x.globalAlpha=1;
    // the pillar: cloud by day, fire by night (Exodus 13:21)
    const px=t.x+t.w*.5,py=t.y+t.h*.63,n=26;for(let pass=0;pass<2;pass++){const al=pass?fire:1-fire;if(al<.03)continue;x.globalCompositeOperation=pass?'lighter':'source-over';if(pass){x.globalAlpha=al*.55;x.drawImage(FXI.fire,px-150,py-330,300,420)}
      for(let i=0;i<n;i++){const u=(i/n+clock/(pass?9000:21000))%1,y=py+14-u*(py+90),w=(pass?50:62)+u*64+Math.sin(i*2.1)*9,sx=Math.sin(u*7+clock/1700+i)*(4+u*9);x.globalAlpha=al*(pass?.5:.34)*Math.min(1,u*9,(1-u)*2.5+.1);x.drawImage((pass?FXI.fl:FXI.cl)[i%3],px+sx-w/2,y-w*.62,w,w*1.250)}}x.globalAlpha=1;x.globalCompositeOperation='source-over';
    x.drawImage(land(a),L,0,FW,H);if(f>0){x.globalAlpha=f;x.drawImage(land(b),L,0,FW,H);x.globalAlpha=1}
    x.globalCompositeOperation='lighter';
    for(const [kind,fx,fy,,h] of LAND.fires){const X=t.x+fx*t.w,Y=t.y+fy*t.h,S=h*t.h*(kind==='camp'?.8:.95),pw=.55+fire*.45;x.globalAlpha=(.3+.5*fire)*(1+.12*Math.sin(clock/90+X));x.drawImage(FXI.fire,X-S*2.4,Y-S*2.6,S*4.8,S*4.8);
      for(let i=0;i<7;i++){const u=(i/7+clock/620+fx)%1,w=S*(1-u*.72)*(kind==='camp'?.95:.8);x.globalAlpha=pw*(1-u)*Math.min(1,u*6+.4);x.drawImage(FXI.fl[i%3],X+Math.sin(clock/130+i*2)*S*.08*u-w/2,Y-u*S*.95-w*.55,w,w*1.2)}}
    const ray=wt('dawn')*.8+wt('day')*.5+wt('dusk')*.35+(G&&G.rest>0?.5:0);if(ray>.03){x.globalAlpha=Math.min(1,ray)*(.8+.2*Math.sin(clock/1900));x.save();x.translate(W/2,0);x.rotate(Math.sin(clock/5200)*.05);x.drawImage(rays,-FW*.72,-14,FW*1.440,H*.95);x.restore()}
    x.globalAlpha=1;x.globalCompositeOperation='source-over'}

  const GY=()=>H-52,U=50;
  // one gatherer with the basket on their head. fr = [frame, facing]
  function kid(name,X,Y,s,frame,dir,fill,sq,alpha){const a=ATL[name],off=LAND.kid[name][frame],w=a.w/128*s,h=a.h/128*s;
    x.globalAlpha=.34*(alpha===undefined?1:alpha);x.fillStyle='#4a1238';x.beginPath();x.ellipse(X,Y+1,s*.62,s*.13,0,0,7);x.fill();x.globalAlpha=alpha===undefined?1:alpha;
    const cy=Y-1.12*s+.0*h,bx=X+off[0]*s*dir,by=Y-off[1]*s,B=ATL.basket,bw=B.w/128*s,bh=B.h/128*s;
    x.save();x.translate(bx,by+.03*s);x.rotate(dir*off[0]*.35+(sq?sq.t:0));const q=sq?sq.v:0;x.scale(1+q*.12,1-q*.16);x.drawImage(IMG[B.f],B.x+fill*B.w,B.y,B.w,B.h,-bw/2,-.22*s-bh/2,bw,bh);x.restore();
    x.save();x.translate(X,cy);x.scale(dir,1);x.drawImage(IMG[a.f],a.x+frame%a.c*a.w,a.y+((frame/a.c)|0)*a.h,a.w,a.h,-w/2,-h/2,w,h);x.restore();x.globalAlpha=1}

  /* ---------- game ---------- */
  const fresh=()=>({x:W/2,tx:W/2,v:0,dir:1,ph:0,items:[],fx:[],pops:[],score:0,lives:3,t:0,dt:0,day:1,week:0,rest:0,spawn:500,streak:0,got:0,manna:0,quail:0,jar:0,nextJar:R(15000,24000),inv:0,hurt:0,stop:0,shake:0,flash:0,sq:{v:0,t:0},cheer:0,keys:{},dust:0});
  const burst=(X,Y,n,kind,sp)=>{for(let i=0;i<n;i++){const a=R(0,6.300),v=R(.03,.2)*(sp||1);G.fx.push({x:X,y:Y,vx:Math.cos(a)*v,vy:Math.sin(a)*v-.09,l:1,d:R(450,850),k:kind,r:R(7,16),a:R(0,6),i:(Math.random()*3)|0})}};
  const pop=(s,X,Y,size,col)=>G.pops.push({g:word(s,size,col),x:clamp(X,40,W-40),y:Y,l:1});
  const speed=()=>(1+(G.t-G.week*22000)/34000);
  const rim=()=>GY()-2.36*U;
  function drop(){const s=speed(),d6=G.day===6;G.spawn=Math.max(d6?170:260,(700-G.t/60)*(d6?.6:1));let k,r=Math.random();
    if(G.t>G.nextJar&&!G.jar){k='jar';G.nextJar=G.t+R(24000,34000)}else k=r<.07?'quail':r<.32+Math.min(.18,G.t/200000)?'rock':'manna';
    const X=R(30,W-30);
    G.items.push({k,x:X,y:-34,v:(R(.12,.2)*(k==='jar'?.8:1))*s*(H/480),f:R(0,16),vf:R(.007,.016)*(Math.random()<.5?-1:1),p:R(0,6.300),b:Math.random()<.5,rot:k==='rock'?R(0,6):0})}
  function caught(it){const Y=rim();if(it.k==='rock'){if(G.inv>0)return;G.lives--;G.streak=0;G.hurt=620;G.inv=1100;G.stop=calm?0:90;G.shake=calm?0:11;G.flash=1;burst(it.x,Y,9,'dust');burst(it.x,Y,7,'crumb',1.4);Snd.hit();if(navigator.vibrate)navigator.vibrate(80);pop('Ouch!',it.x,Y-24,20,'#ffb3c0');hud();return}
    if(it.k==='jar'){G.jar=6500;burst(it.x,Y,22,'star',1.5);Snd.jar();pop('Golden jar!',it.x,Y-26,20,'#ffe27a');hud();return}
    const q=it.k==='quail';G.score+=q?50:10;G.streak++;G.got++;q?G.quail++:G.manna++;G.sq.v=1;burst(it.x,Y,q?18:7,'star',q?1.5:1);if(!q)burst(it.x,Y,3,'crumb');pop(q?'+50':'+10',it.x,Y-20,q?26:17,q?'#ffd33d':'#ffffff');q?Snd.quail():Snd.manna(G.streak);
    const w={10:'Sweet!',25:'Abundant!',50:'Overflowing!',100:'Hallelujah!'}[G.streak];if(w){pop(w,W/2,H*.4,30,'#ffe27a');G.cheer=500}
    hud(1);if(navigator.vibrate)navigator.vibrate(q?25:8)}
  function nextDay(){G.dt=0;G.got=0;G.day++;if(G.day===7){G.rest=REST;for(const i of G.items)burst(i.x,i.y,4,'star');G.items=[];Snd.rest();banner('Sabbath rest','\u201cSo the people rested on the seventh day.\u201d<br>Exodus 16:30');if(G.lives<3){G.lives++;hud(0,G.lives-1)}}
    else{if(G.day>7){G.day=1;G.week++;G.nextJar=G.t+4000}Snd.day();banner(G.week?`Week ${G.week+1}, day ${G.day}`:`Day ${G.day}`,G.day===6?'Double portion! Twice as much falls today.':['','Gather your morning bread','Fresh every morning','Keep gathering','Watch for the stones','Halfway through the camp','Almost there'][G.day])}hud()}
  function step(dt){clock+=dt;if(!G)return;const g=G;
    for(const p of g.fx){p.x+=p.vx*dt;p.y+=p.vy*dt;p.vy+=p.k==='dust'?-.00003*dt:.00042*dt;p.l-=dt/p.d}g.fx=g.fx.filter(p=>p.l>0);for(const p of g.pops){p.y-=.045*dt*p.l;p.l-=dt/950}g.pops=g.pops.filter(p=>p.l>0);
    g.shake=Math.max(0,g.shake-dt*.025);g.flash=Math.max(0,g.flash-dt/380);g.sq.v=Math.max(0,g.sq.v-dt/170);g.inv=Math.max(0,g.inv-dt);g.hurt=Math.max(0,g.hurt-dt);g.cheer=Math.max(0,g.cheer-dt);
    if(mode!=='play')return;if(g.stop>0){g.stop-=dt;return}
    if(g.keys.ArrowLeft)g.tx-=.5*dt;if(g.keys.ArrowRight)g.tx+=.5*dt;g.tx=clamp(g.tx,34,W-34);const px=g.x;g.x+=(g.tx-g.x)*(1-Math.exp(-dt/38));g.v=(g.x-px)/dt;if(Math.abs(g.v)>.03)g.dir=g.v>0?1:-1;g.ph+=Math.abs(g.x-px)/62;g.sq.t+=(clamp(-g.v*.22,-.16,.16)-g.sq.t)*.2;
    g.dust-=dt;if(Math.abs(g.v)>.12&&g.dust<=0){g.dust=85;g.fx.push({x:g.x-g.dir*14,y:GY()-3,vx:-g.dir*.02,vy:-.025,l:.7,d:620,k:'dust',r:13,a:0,i:(Math.random()*3)|0})}
    if(g.rest>0){g.rest-=dt;if(Math.random()<dt/90)g.fx.push({x:R(0,W),y:R(0,H*.7),vx:0,vy:.01,l:1,d:900,k:'star',r:R(8,18),a:0,i:0});if(g.rest<=0){nextDay()}return}
    g.t+=dt;g.dt+=dt;if(g.jar>0){g.jar-=dt;if(g.jar<=0)g.jar=0;jarUi()}
    if(g.dt>DAY){nextDay();if(g.rest>0)return}
    g.spawn-=dt;if(g.spawn<=0&&g.dt<DAY-500)drop();const Y=rim();
    for(const it of g.items){const py=it.y;it.y+=it.v*dt;it.f+=it.vf*dt;if(it.k==='quail')it.x=clamp(it.x+Math.sin(clock/300+it.p)*.07*dt,20,W-20);if(it.k==='rock')it.rot+=it.vf*.1*dt;
      if(g.jar&&(it.k==='manna'||it.k==='quail')&&it.y>H*.18)it.x+=(g.x-it.x)*(1-Math.exp(-dt/170));
      // the basket's mouth, wide enough that a fast drop can't skip past it
      if(!it.miss&&it.y>=Y-6&&py<=Y+34&&Math.abs(it.x-g.x)<(it.k==='rock'?37:43)){it.hit=1;caught(it)}else if(it.y>GY()+2){it.hit=1;burst(it.x,GY(),3,'dust',.4);if(it.k==='manna')burst(it.x,GY()-4,3,'crumb',.7)}}
    g.items=g.items.filter(i=>!i.hit);if(g.lives<=0)over()}
  function draw(){x.setTransform(K,0,0,K,size.ox*K,0);const g=G;x.save();if(g&&g.shake>0)x.translate(R(-g.shake,g.shake)*.6,R(-g.shake,g.shake)*.6);scene();
    if(mode==='title'){const y=H-(root.clientHeight<600?124:106),s=Math.min(82,H*.115,(root.clientHeight<600?56:99)),sel=who==='eli';for(const n of ['eli','tirzah']){const on=n===who,X=n==='eli'?W*.27:W*.73;if(on){x.globalCompositeOperation='lighter';x.globalAlpha=.75;x.drawImage(FXI.gold,X-95,y-s*2.5,190,s*3);x.globalAlpha=1;x.globalCompositeOperation='source-over'}
        const hop=on?((clock/900)%2.200):9,fr=hop<1?18+Math.min(4,(hop*5)|0):((clock/130+(n==='eli'?0:3))|0)%8;kid(n,X,y,on?s:s*.86,fr,1,on?3:1)}}
    if(g){const gy=GY();x.fillStyle='#4a1238';for(const it of g.items){const u=clamp(it.y/gy,0,1);x.globalAlpha=.08+.24*u*u;x.beginPath();x.ellipse(it.x,gy+3,8+11*u,2.500+2.500*u,0,0,7);x.fill()}x.globalAlpha=1;
      for(const it of g.items){const m=it.k;if(m!=='rock'){x.globalCompositeOperation='lighter';const w=m==='manna'?78:112;x.globalAlpha=m==='manna'?.5:.8;x.drawImage(m==='manna'?FXI.white:FXI.gold,it.x-w/2,it.y-w/2,w,w);x.globalAlpha=(m==='manna'?.16:.3);x.drawImage(FXI.white,it.x-9,it.y-74,18,84);x.globalCompositeOperation='source-over';x.globalAlpha=1}
        else if(it.y>H*.3){x.globalAlpha=Math.min(.75,(it.y-H*.3)/160);x.drawImage(FXI.red,it.x-40,it.y-40,80,80);x.globalAlpha=1}
        const n=ATL[m==='rock'?(it.b?'rocka':'rockb'):m].n,f=((it.f%n)+n)%n|0;if(m==='manna')spr('manna',f,it.x,it.y,46);else if(m==='quail')spr('quail',(clock/38+it.p*3|0)%8,it.x,it.y,68,Math.sin(clock/300+it.p)*.16);else if(m==='jar')spr('jar',f%8,it.x,it.y,68);else spr(it.b?'rocka':'rockb',f,it.x,it.y,52,it.rot);
        if(m!=='rock'){const tw=Math.sin(clock/170+it.p);if(tw>.5){const r=(tw-.5)*34;x.globalAlpha=(tw-.5)*2;x.drawImage(star4,it.x+13-r/2,it.y-13-r/2,r,r);x.globalAlpha=1}}}
      if(g.jar>0){x.globalCompositeOperation='lighter';x.globalAlpha=.5+.2*Math.sin(clock/110);x.drawImage(FXI.gold,g.x-95,rim()-95,190,230);x.globalAlpha=1;x.globalCompositeOperation='source-over'}
      const fr=g.hurt>0?23:g.rest>0||(g.cheer>0&&Math.abs(g.v)<.1)?18+((clock/110|0)%5):Math.abs(g.v)>.035?8+((g.ph*10|0)%10):(clock/120|0)%8;
      if(mode!=='over')kid(who,g.x,gy,U,fr,g.dir,g.got?Math.min(4,1+(g.got/6|0)):0,g.sq,g.inv>0&&(clock/70|0)%2?.45:1);
      for(const p of g.fx){x.globalAlpha=clamp(p.l*1.300,0,1)*(p.k==='dust'?.5:1);if(p.k==='star'){x.globalCompositeOperation='lighter';const r=p.r*(.4+p.l);x.drawImage(FXI.gold,p.x-r,p.y-r,r*2,r*2);x.drawImage(star4,p.x-r/2,p.y-r/2,r,r);x.globalCompositeOperation='source-over'}else if(p.k==='crumb'){x.fillStyle='#fff3d2';x.beginPath();x.arc(p.x,p.y,p.r*.2,0,7);x.fill()}else{const r=p.r*(2.400-p.l*1.200);x.drawImage(FXI.cl[p.i],p.x-r,p.y-r,r*2,r*2)}}
      for(const p of g.pops){x.globalAlpha=clamp(p.l*2,0,1);const s=.5*(p.l>.85?1+(1-p.l)*2.400:1.360-clamp((.85-p.l)*3,0,1)*.36),w=p.g.width*s,h=p.g.height*s;x.drawImage(p.g,p.x-w/2,p.y-h/2,w,h)}x.globalAlpha=1}
    x.restore();if(g&&g.flash>0){x.globalAlpha=g.flash*.38;x.fillStyle='#ff1f47';x.fillRect(-size.ox,0,size.w,H);x.globalAlpha=1}}
  const loop=ts=>{if(dead)return;if(!root.isConnected){destroy();return}const dt=Math.min(50,ts-(last||ts));last=ts;if(mode!=='pause'&&mode!=='load'){step(dt);draw()}raf=requestAnimationFrame(loop)};

  /* ---------- screens ---------- */
  const $=s=>ui.querySelector(s);
  const sndBtn=()=>`<button type="button" class="mg-round" data-a="snd" aria-label="Sound" aria-pressed="${!Snd.mute}">${svg(Snd.mute?'off':'on')}</button>`;
  function title(){mode='title';G=null;Snd.stop();ui.innerHTML=`${full?`<div class="mg-tl"><button type="button" class="mg-round" data-a="exit" aria-label="Close the game">${svg('x')}</button></div>`:''}<div class="mg-tr">${sndBtn()}</div>
    <div class="mg-logo"><img src="${base}logo.webp" alt="Manna Catch" draggable="false"></div>
    <div class="mg-how"><div><i style="${ico('manna',1,46)}"></i>Catch<br><span class="g">+10</span></div><div><i style="${ico('quail',1,46)}"></i>Quail<br><span class="g">+50</span></div><div><i style="${ico('rocka',0,46)}"></i>Dodge<br><span class="r">3 hits</span></div></div>
    <button type="button" class="mg-pick l" data-a="eli" aria-pressed="${who==='eli'}" aria-label="Play as Eli"><span class="o">Eli</span></button><button type="button" class="mg-pick r" data-a="tirzah" aria-pressed="${who==='tirzah'}" aria-label="Play as Tirzah"><span class="o">Tirzah</span></button>
    <div class="mg-go"><button type="button" class="mg-big o" data-a="play">Play</button></div>`}
  function playUi(){ui.innerHTML=`<div class="mg-hud"><div class="mg-pill mg-score o"><i style="${ico('manna',1,38)}"></i><span id="mgs">0</span></div><div class="mg-pill mg-hearts" role="img" aria-label="Hearts">${[0,1,2].map(()=>`<i></i>`).join('')}</div><button type="button" class="mg-round" data-a="pause" aria-label="Pause">${svg('pause')}</button></div><div class="mg-day o"><b></b>${'<i></i>'.repeat(7)}</div><div class="mg-jar" hidden><i style="${ico('jar',0,43)}"></i></div><div id="mgb"></div>`;hud()}
  function hud(b,p){const s=$('#mgs');if(!s)return;s.textContent=fmt(G.score);if(b){const e=$('.mg-score');e.classList.remove('bump');void e.offsetWidth;e.classList.add('bump')}
    ui.querySelectorAll('.mg-hearts i').forEach((e,i)=>{const on=i<G.lives,k=on?'1':'0';if(e.dataset.k!==k){e.style.cssText=ico('heart',on?0:1,30);if(e.dataset.k)e.classList.add('pop'),setTimeout(()=>e.classList.remove('pop'),520);e.dataset.k=k}});$('.mg-hearts').setAttribute('aria-label',G.lives+' hearts left');
    $('.mg-day b').textContent=G.day===7?'Sabbath':'Day '+G.day;ui.querySelectorAll('.mg-day i').forEach((e,i)=>e.classList.toggle('on',i<G.day));jarUi()}
  function jarUi(){const j=$('.mg-jar');if(!j)return;j.hidden=!(G.jar>0);if(G.jar>0)j.style.setProperty('--p',G.jar/65+'%')}
  function banner(a,b){const e=document.getElementById('mgb');if(!e||!ui.contains(e))return;const d=document.createElement('div');d.className='mg-ban o';d.style.position='absolute';d.innerHTML=`<b>${a}</b><span>${b}</span>`;ui.querySelectorAll('.mg-ban').forEach(o=>o.remove());ui.appendChild(d);setTimeout(()=>d.remove(),a==='Sabbath rest'?4600:2400);if(a==='Sabbath rest')d.style.animationDuration='4.5s'}
  function start(){Snd.up();if(matchMedia('(max-width:760px),(pointer:coarse)').matches)setFull(true);G=fresh();mode='play';last=0;playUi();banner('Day 1','Gather your morning bread');Snd.day();Snd.stop();Snd.play()}
  function pause(){if(mode!=='play')return;mode='pause';Snd.stop();const d=document.createElement('div');d.className='mg-shade';d.innerHTML=`<div class="mg-card" role="dialog" aria-label="Paused"><div class="mg-rib o">Paused</div><div class="mg-col"><button type="button" class="mg-big o" data-a="resume">Resume</button><button type="button" class="mg-big b s o" data-a="play">Start over</button><button type="button" class="mg-big b s o" data-a="home">Quit</button><div style="display:grid;place-items:center">${sndBtn()}</div></div></div>`;ui.appendChild(d);d.querySelector('button').focus({preventScroll:true})}
  function resume(){const d=$('.mg-shade');if(d)d.remove();mode='play';last=0;Snd.up();Snd.play()}
  function over(){mode='over';Snd.stop();Snd.over();const sc=Math.min(CAP,G.score),st=sc>=1500?3:sc>=700?2:sc>=200?1:0,g=G;burst(g.x,GY()-50,24,'star',1.500);
    setTimeout(()=>{if(dead||G!==g||mode!=='over')return;const days=g.week*7+g.day;ui.innerHTML=`<div class="mg-shade"><div class="mg-card" role="dialog" aria-label="Game over"><div class="mg-rib o">${st>2?'Overflowing!':st>1?'Well gathered!':st?'Good gathering!':'Try again!'}</div><div class="mg-stars" role="img" aria-label="${st} of 3 stars">${[0,1,2].map(i=>`<i style="${ico(i<st?'star':'staroff',0,i===1?96:74)};animation-delay:${.25+i*.22}s"></i>`).join('')}</div><div class="mg-tot" id="mgt">0</div><small>points</small>
      <div class="mg-st"><div><i style="${ico('manna',1,34)}"></i>${g.manna}<small>manna</small></div><div><i style="${ico('quail',1,34)}"></i>${g.quail}<small>quail</small></div><div><i style="${ico('basket',3,40)};width:40px;height:30px;margin:2px auto"></i>${days}<small>${days===1?'day':'days'}</small></div></div>
      <div class="mg-slot"></div><div class="mg-row" style="display:block"><button type="button" class="mg-big o" data-a="play">Play again</button></div><div class="mg-row"><button type="button" class="mg-big b s o" data-a="home">Home</button>${opt.onBoard?'<button type="button" class="mg-big b s o" data-a="board">Top 10</button>':''}</div></div></div>`;
      for(let i=0;i<st;i++)setTimeout(()=>mode==='over'&&Snd.star(i),350+i*220);const el=document.getElementById('mgt'),t0=performance.now(),cnt=n=>{if(!el.isConnected)return;const u=clamp((n-t0)/900,0,1);el.textContent=fmt(sc*(1-(1-u)**3));if(u<1)requestAnimationFrame(cnt)};requestAnimationFrame(cnt);
      try{opt.onEnd&&opt.onEnd(sc,$('.mg-slot'))}catch(e){console.error(e)}},750)}
  let mark=null;function setFull(on){if(on===full)return;full=on;if(on){mark=document.createComment('mg');root.before(mark);document.body.appendChild(root)}else if(mark){if(mark.isConnected)mark.replaceWith(root);else root.remove();mark=null}root.classList.toggle('mg-full',on);document.body.classList.toggle('mg-lock',on);size()}
  const act={eli(){who='eli';store('torch-manna-who',who);pick()},tirzah(){who='tirzah';store('torch-manna-who',who);pick()},play:start,pause,resume,home(){title()},exit(){setFull(false);title()},board(){setFull(false);title();opt.onBoard()},
    snd(b){Snd.up();Snd.set(!Snd.mute);b.innerHTML=svg(Snd.mute?'off':'on');b.setAttribute('aria-pressed',!Snd.mute)}};
  const pick=()=>{Snd.up();Snd.manna(who==='eli'?3:5);ui.querySelectorAll('.mg-pick').forEach(b=>b.setAttribute('aria-pressed',b.dataset.a===who))};
  ui.addEventListener('click',e=>{const b=e.target.closest('[data-a]');if(b&&act[b.dataset.a])act[b.dataset.a](b)});
  const mv=e=>{if(!G||mode!=='play')return;const r=c.getBoundingClientRect();G.tx=clamp((e.clientX-r.left)/r.width*size.w-size.ox,34,W-34)};
  c.addEventListener('pointerdown',e=>{mv(e);try{c.setPointerCapture(e.pointerId)}catch(_){}});c.addEventListener('pointermove',mv);c.addEventListener('touchmove',e=>{if(mode==='play'&&e.cancelable)e.preventDefault()},{passive:false});
  const kd=e=>{if(e.key==='Escape'){mode==='play'?pause():mode==='pause'?resume():0;return}if(!G||mode!=='play'||!e.key.startsWith('Arrow'))return;G.keys[e.key]=1;e.preventDefault()},ku=e=>{if(G)G.keys[e.key]=0},hide=()=>{if(document.hidden)pause()},nav=()=>{if(full)destroy()};
  addEventListener('keydown',kd);addEventListener('keyup',ku);document.addEventListener('visibilitychange',hide);addEventListener('hashchange',nav);const ro=new ResizeObserver(()=>{size();if(mode==='pause')draw()});ro.observe(root);
  function destroy(){if(dead)return;dead=true;cancelAnimationFrame(raf);Snd.stop();ro.disconnect();removeEventListener('keydown',kd);removeEventListener('keyup',ku);document.removeEventListener('visibilitychange',hide);removeEventListener('hashchange',nav);document.body.classList.remove('mg-lock');root.remove()}
  const go=()=>load(base,p=>{const b=$('.mg-load i');if(b)b.style.width=p*100+'%'}).then(()=>{if(dead)return;size();title();raf=requestAnimationFrame(loop)}).catch(()=>{ui.innerHTML='<div class="mg-load"><button type="button" class="mg-big s" style="width:60%">Couldn\u2019t load. Try again</button></div>';ui.querySelector('button').onclick=()=>{ui.innerHTML='<div class="mg-load"><div><i></i></div></div>';go()}});go();
  return{destroy,_t:{get G(){return G},get mode(){return mode},step,draw,over,get rim(){return rim()}}}}
window.MannaCatch={mount}})();
