/* TORCH badges: "Minted Relics" Power-Up set (Philip picked it Dec 21 2026).
   Loaded only on My TORCH (#torchbearer) and public profiles (#u-name), see bdLoad() in index.html.
   Art: shared SVG sprite (metals, enamels, frames per tier), relief icons, no text inside the art.
   Design page: https://claude.ai/artifact/1oyypucDSyuyktk3vnEsYn
   Counts: on-device tracker in index.html (localStorage torch-bd) + Supabase stats (follows, saves,
   ratings, votes, testimonies, hearts, games). Counts sync to table badge_counts once supabase/badges.sql is run. */
(function(){
/* Art pass after the V2 launch (Philip, Dec 22, 2026): redraw the Pillar of Fire frame (level 5) for every badge. Until then this art stays live. */
const TIERS=[
 {lv:'Ember',metal:'Forged copper on basalt',sw:'#C77B4A',hair:'rgba(227,140,90,.5)'},
 {lv:'Flame',metal:'Gunmetal, ruby enamel, rose gold',sw:'#D9506E',hair:'rgba(232,160,168,.5)'},
 {lv:'Torch',metal:'18k gold, navy enamel, guilloché',sw:'#E3B04B',hair:'rgba(227,176,75,.5)'},
 {lv:'Beacon',metal:'Platinum star, champagne glass',sw:'#E5E7EB',hair:'rgba(229,231,235,.5)'},
 {lv:'Pillar of Fire',metal:'White gold, fire opal, crown',sw:'#FFD9A0',hair:'rgba(255,217,160,.6)'}
];
const f1=n=>n.toFixed(1);
const P=(cx,cy,r,a)=>f1(cx+r*Math.sin(a))+' '+f1(cy-r*Math.cos(a));
const burst=(cx,cy,ro,ri,n,rot=0)=>{let p=[];for(let i=0;i<n*2;i++){const r=i%2?ri:ro;p.push(P(cx,cy,r,i/(n*2)*Math.PI*2+rot).replace(' ',','))}return p.join(' ')};
const poly=(n,R,rot,cx=100,cy=100)=>{let p=[];for(let i=0;i<n;i++)p.push(P(cx,cy,R,rot+i/n*Math.PI*2).replace(' ',','));return p.join(' ')};
const short=n=>typeof n==='string'?n:n>=1000?(n%1000?(n/1000).toFixed(1):n/1000)+'K':String(n);
const full=n=>typeof n==='string'?n:n.toLocaleString('en-US');
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));

/* ---------- shared sprite: metals, enamels, patterns, filters, frames, clips ---------- */
const lin=(id,st,rev)=>`<linearGradient id="${id}" x1="${rev?1:0}" y1="${rev?1:0}" x2="${rev?0:1}" y2="${rev?0:1}">${st.map((c,i)=>`<stop offset="${f1(i/(st.length-1)*100)}%" stop-color="${c}"/>`).join('')}</linearGradient>`;
const vert=(id,st)=>`<linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1">${st.map((c,i)=>`<stop offset="${f1(i/(st.length-1)*100)}%" stop-color="${c}"/>`).join('')}</linearGradient>`;
const rad=(id,st,cx=.5,cy=.5,r=.5)=>`<radialGradient id="${id}" cx="${cx}" cy="${cy}" r="${r}">${st.map(([o,c,a=1])=>`<stop offset="${o}" stop-color="${c}" stop-opacity="${a}"/>`).join('')}</radialGradient>`;
const M={
 copper:['#F8D0AC','#DE9461','#A4552A','#6A2E13','#8E4520','#C9773F','#F0A874'],
 gun:['#B4BCC6','#6E7682','#3A4049','#1B1F25','#2B3038','#565E69','#8E97A2'],
 rose:['#FFE6DD','#ECAD9B','#BE7665','#8A4A3D','#A9604F','#D9958A','#F7C9BB'],
 gold:['#FFF6CC','#F4D272','#CF9A32','#8A5A12','#A26E17','#D6A33A','#F9DC86'],
 plat:['#FFFFFF','#EDF0F4','#B9C0CA','#7E8590','#9CA3AD','#D2D7DE','#F7F8FA'],
 wg:['#FFFFFF','#FFF7DE','#EFD9A2','#B8955A','#CFAE6E','#EBD39C','#FFF9EA'],
 bull:['#FFF2B0','#F3C64E','#C08D12','#7A5200','#96680A','#D4A126','#FFE48A'],
 ti:['#575E69','#22262D','#0C0E12','#1A1D23','#2E333B','#121418','#454B55']
};
let D='';
for(const k in M){D+=lin('m-'+k,M[k])+lin('m-'+k+'-in',M[k],1)}
D+=vert('r-copper',['#FFE3CC','#F0AE7E','#B96A3B','#7E3A17']);
D+=vert('r-rose',['#FFFFFF','#FFE6DE','#E9AA99','#A35E50']);
D+=vert('r-gold',['#FFFBE3','#F7D985','#C9932C','#80520F']);
D+=vert('r-plat',['#FFFFFF','#EEF1F5','#B5BCC6','#7D8590']);
D+=vert('r-wg',['#FFFFFF','#FFF6DC','#EAD29C','#B48F55']);
D+=vert('r-bull',['#FFF6C4','#F6CF5E','#C8920F','#7A5200']);
D+=vert('r-sock',['#05080F','#26314D']);
D+=rad('e-basalt',[[0,'#2E2622'],[.6,'#15100E'],[1,'#060404']],.5,.42,.6);
D+=rad('e-glow',[[0,'#FF7A2F',.55],[.5,'#FF4D00',.18],[1,'#FF4D00',0]]);
D+=rad('e-ruby',[[0,'#FF8FA8'],[.3,'#E8244F'],[.68,'#A1123A'],[1,'#4A0418']],.4,.34,.75);
D+=rad('e-navy',[[0,'#34589F'],[.5,'#172D61'],[1,'#081332']],.42,.36,.72);
D+=rad('e-champ',[[0,'#FFFDF2'],[.3,'#FFEDB3'],[.66,'#EDBE5E'],[1,'#A06A1C']],.45,.38,.7);
D+=rad('e-opal',[[0,'#FFFDF0'],[.2,'#FFE09A'],[.42,'#FF9A45'],[.6,'#FF4D5E'],[.78,'#B0479E'],[.92,'#4B5FD6'],[1,'#1E2A78']],.44,.36,.8);
D+=rad('e-onyx',[[0,'#30343F'],[.55,'#0F1117'],[1,'#000']],.42,.36,.75);
D+=rad('e-core',[[0,'#FFFFFF',.95],[.35,'#FFE7A8',.55],[1,'#FFB347',0]]);
D+=rad('e-aura',[[0,'#FFC46B',.6],[.45,'#FF6A1A',.22],[1,'#FF3366',0]]);
D+=rad('e-spec',[[0,'#FFFFFF',.5],[.35,'#FFFFFF',.12],[1,'#FFFFFF',0]],.3,.22,.62);
D+=rad('e-sock',[[0,'#0B1120'],[.85,'#0A0F1B'],[1,'#05070D']],.5,.4,.6);
D+=`<radialGradient id="e-ray" gradientUnits="userSpaceOnUse" cx="100" cy="100" r="104"><stop offset=".55" stop-color="#FFF3D1" stop-opacity=".75"/><stop offset="1" stop-color="#FFF3D1" stop-opacity="0"/></radialGradient>`;
D+=`<linearGradient id="g-iris" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FFE3F1"/><stop offset=".25" stop-color="#A5F3FC"/><stop offset=".5" stop-color="#FDE68A"/><stop offset=".75" stop-color="#FBCFE8"/><stop offset="1" stop-color="#C7D2FE"/></linearGradient>`;
D+=`<linearGradient id="g-sweep" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#fff" stop-opacity="0"/><stop offset=".42" stop-color="#fff" stop-opacity="0"/><stop offset=".5" stop-color="#fff" stop-opacity=".7"/><stop offset=".58" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>`;
D+=`<pattern id="p-hammer" width="11" height="11" patternUnits="userSpaceOnUse"><circle cx="3" cy="3" r="3.2" fill="#fff" opacity=".07"/><circle cx="8.5" cy="8.5" r="2.6" fill="#000" opacity=".12"/></pattern>`;
D+=`<pattern id="p-brush" width="6" height="2.4" patternUnits="userSpaceOnUse"><rect width="6" height=".6" fill="#fff" opacity=".05"/></pattern>`;
D+=`<filter id="f-deep" x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="0" dy="4" stdDeviation="4.5" flood-color="#000" flood-opacity=".55"/></filter>`;
D+=`<filter id="f-icon" x="-20%" y="-20%" width="140%" height="150%"><feDropShadow dx="0" dy="2" stdDeviation="1.6" flood-color="#000" flood-opacity=".6"/></filter>`;

/* guilloché: fine sunburst + rings */
let gl='';for(let i=0;i<96;i++){const a=i/96*Math.PI*2;gl+=`M${P(100,100,10,a)}L${P(100,100,66,a)}`}
D+=`<g id="guil"><path d="${gl}" stroke="#fff" stroke-opacity=".08" stroke-width=".5"/>${[22,34,46,58].map(r=>`<circle cx="100" cy="100" r="${r}" fill="none" stroke="#fff" stroke-opacity=".07" stroke-width=".5"/>`).join('')}</g>`;
/* shapes */
const scal=(R,n,d)=>{let s='';for(let i=0;i<=360;i++){const a=i/360*Math.PI*2,r=R-d+d*Math.pow(Math.abs(Math.cos(n*a/2)),.55);s+=(i?'L':'M')+P(100,100,r,a)}return s+'Z'};
const SC=scal(88,22,5);
const OCT=R=>poly(8,R,Math.PI/8);
const STAR=(ro,ri,rot=0)=>burst(100,100,ro,ri,8,rot);
const HEX=R=>poly(6,R,0);
const SHD='M100 30L140 43V95C140 124 122 143 100 156C78 143 60 124 60 95V43Z';
const shp=(z,d=SHD)=>`<path d="${d}" transform="translate(100 95) scale(${z}) translate(-100 -95)"`;
const hair=(o)=>`fill="none" stroke="#fff" stroke-opacity="${o}" stroke-width="1"`;
/* Tier 1 Ember: hammered copper coin, basalt field, ember underlight */
D+=`<symbol id="fr1" viewBox="0 0 200 200">
<circle cx="100" cy="100" r="86" fill="url(#m-copper)" filter="url(#f-deep)"/>
<circle cx="100" cy="100" r="86" fill="url(#p-hammer)"/>
<circle cx="100" cy="100" r="85.5" ${hair(.5)}/>
<circle cx="100" cy="100" r="77" fill="url(#m-copper-in)"/>
<circle cx="100" cy="100" r="71" fill="url(#e-basalt)"/>
<circle cx="100" cy="100" r="71" fill="none" stroke="#000" stroke-opacity=".7" stroke-width="2.5"/>
<path d="M${P(100,100,70,1.9)}A70 70 0 0 1 ${P(100,100,70,3.6)}" fill="none" stroke="#FF9A5A" stroke-opacity=".45" stroke-width="1.4"/>
<circle cx="100" cy="118" r="56" fill="url(#e-glow)"/>
</symbol>`;
/* Tier 2 Flame: gunmetal octagon, rose-gold trim, ruby enamel with facets */
let fac2='';for(let i=0;i<8;i++){const a0=Math.PI/8+i/8*Math.PI*2,a1=a0+Math.PI/4;fac2+=`<path d="M100 100L${P(100,100,74,a0)}L${P(100,100,74,a1)}Z" fill="${i%2?'#000':'#fff'}" opacity="${i%2?.13:.06}"/>`}
D+=`<symbol id="fr2" viewBox="0 0 200 200">
<polygon points="${OCT(93)}" fill="url(#m-gun)" filter="url(#f-deep)" stroke-linejoin="round"/>
<polygon points="${OCT(92.5)}" ${hair(.45)}/>
<polygon points="${OCT(85)}" fill="url(#m-gun-in)"/>
<polygon points="${OCT(81)}" fill="url(#m-rose)"/>
<polygon points="${OCT(80.5)}" ${hair(.55)}/>
<polygon points="${OCT(74)}" fill="url(#e-ruby)"/>
${fac2}
<path d="M100 30L121 66L112 64L126 96L100 82L74 96L88 64L79 66Z" fill="#fff" opacity=".05"/>
<polygon points="${OCT(74)}" fill="url(#e-spec)"/>
<polyline points="${[5,6,7].map(i=>P(100,100,80.5,Math.PI/8+i/8*Math.PI*2).replace(' ',',')).join(' ')}" fill="none" stroke="#fff" stroke-opacity=".85" stroke-width="1.6" stroke-linecap="round"/>
</symbol>`;
/* Tier 3 Torch: scalloped gold crest, fluted border, navy enamel, guilloché */
let flute='';for(let i=0;i<64;i++){const a=i/64*Math.PI*2;flute+=`M${P(100,100,75,a)}L${P(100,100,82,a)}`}
D+=`<symbol id="fr3" viewBox="0 0 200 200">
<g filter="url(#f-deep)"><path d="M80 24L84 6L93 15L100 0L107 15L116 6L120 24Z" fill="url(#m-gold)" stroke-linejoin="round"/><path d="${SC}" fill="url(#m-gold)"/></g>
<path d="M80 24L84 6L93 15L100 0L107 15L116 6L120 24" ${hair(.55)}/>
<path d="${SC}" ${hair(.55)}/>
<path d="${flute}" stroke="#5E3B08" stroke-opacity=".45" stroke-width="1.4"/>
<circle cx="100" cy="100" r="74" fill="url(#m-gold-in)"/>
<circle cx="100" cy="100" r="74" ${hair(.35)}/>
<circle cx="100" cy="100" r="67" fill="url(#e-navy)"/>
<use href="#guil"/>
<circle cx="100" cy="100" r="67" fill="none" stroke="#F4D272" stroke-opacity=".75" stroke-width="1.3"/>
<circle cx="100" cy="100" r="67" fill="url(#e-spec)" opacity=".7"/>
</symbol>`;
/* Tier 4 Beacon: rays, faceted platinum 8-point star, gold bezel, champagne glass */
let ray4='';for(let i=0;i<16;i++){const a=Math.PI/16+i/16*Math.PI*2,w=.035;ray4+=`M${P(100,100,58,a-w)}L${P(100,100,104,a)}L${P(100,100,58,a+w)}Z`}
let fac4='';for(let i=0;i<8;i++){const a=i/8*Math.PI*2,h=Math.PI/8;fac4+=`<path d="M100 100L${P(100,100,94,a)}L${P(100,100,66,a-h)}Z" fill="#fff" opacity=".2"/><path d="M100 100L${P(100,100,94,a)}L${P(100,100,66,a+h)}Z" fill="#000" opacity=".16"/>`}
let prism='';for(let i=0;i<12;i++){const a0=i/12*Math.PI*2,a1=a0+Math.PI/6;prism+=`<path d="M100 100L${P(100,100,55,a0)}L${P(100,100,55,a1)}Z" fill="${i%2?'#7A4A0A':'#fff'}" opacity="${i%2?.1:.16}"/>`}
D+=`<symbol id="fr4" viewBox="0 0 200 200">
<path d="${ray4}" fill="url(#e-ray)"/>
<polygon points="${STAR(94,66)}" fill="url(#m-plat)" filter="url(#f-deep)" stroke-linejoin="round"/>
${fac4}
<polygon points="${STAR(94,66)}" ${hair(.7)} stroke-linejoin="round"/>
<polygon points="${STAR(80,62,Math.PI/8)}" fill="url(#m-plat-in)" stroke-linejoin="round"/>
<polygon points="${STAR(80,62,Math.PI/8)}" ${hair(.45)}/>
<circle cx="100" cy="100" r="61" fill="url(#m-gold)"/>
<circle cx="100" cy="100" r="60.5" ${hair(.6)}/>
<circle cx="100" cy="100" r="55" fill="url(#e-champ)"/>
${prism}
<circle cx="100" cy="100" r="40" fill="url(#e-core)"/>
<circle cx="100" cy="100" r="55" fill="url(#e-spec)"/>
</symbol>`;
/* Tier 5 Pillar of Fire: faceted pinions, layered white-gold shield, fire opal, crown */
const blade=(ang,len,w)=>{const a=ang*Math.PI/180,rx=132,ry=92,dx=Math.cos(a),dy=-Math.sin(a),px=-dy,py=dx,tx=rx+dx*len,ty=ry+dy*len,m=.42;
 const s1x=rx+dx*len*m+px*w,s1y=ry+dy*len*m+py*w,s2x=rx+dx*len*m-px*w*.55,s2y=ry+dy*len*m-py*w*.55;
 return `<path d="M${rx} ${ry}L${f1(s2x)} ${f1(s2y)}L${f1(tx)} ${f1(ty)}Z" fill="url(#m-wg)"/><path d="M${rx} ${ry}L${f1(s1x)} ${f1(s1y)}L${f1(tx)} ${f1(ty)}Z" fill="url(#m-gold-in)"/><path d="M${rx} ${ry}L${f1(tx)} ${f1(ty)}" stroke="#fff" stroke-opacity=".7" stroke-width=".8"/>`};
const wingR=[[-26,56,9],[-4,64,10],[18,66,11],[40,62,10],[62,54,9]].reverse().map(b=>blade(...b)).join('');
let fac5='';[[100,30],[140,43],[140,95],[100,156],[60,95],[60,43]].forEach(([x,y])=>{fac5+=`M100 95L${x} ${y}`});
D+=`<symbol id="fr5" viewBox="0 0 200 200">
<g filter="url(#f-deep)"><g>${wingR}</g><g transform="translate(200 0) scale(-1 1)">${wingR}</g>
${shp(1.1)} fill="url(#m-wg)"/></g>
${shp(1.1)} fill="none" stroke="url(#g-iris)" stroke-width="1.6" stroke-opacity=".9"/>
${shp(1)} fill="url(#m-gold)"/>
${shp(.99)} ${hair(.6)}/>
${shp(.86)} fill="url(#e-opal)"/>
<g transform="translate(100 95) scale(.86) translate(-100 -95)"><path d="${fac5}" stroke="#fff" stroke-opacity=".14" stroke-width="1"/></g>
${shp(.86)} fill="url(#e-spec)"/>
<circle cx="100" cy="98" r="36" fill="url(#e-core)" opacity=".55"/>
<g filter="url(#f-icon)"><path d="M80 30L76 10L89 19L100 2L111 19L124 10L120 30Z" fill="url(#m-wg)" stroke-linejoin="round"/><path d="M80 30H120" stroke="#B8955A" stroke-width="1.5"/></g>
<path d="M76 10L89 19L100 2L111 19L124 10" ${hair(.8)} stroke-linejoin="round"/>
<path d="M100 13L104 18L100 23L96 18Z" fill="url(#e-opal)" stroke="#fff" stroke-opacity=".7" stroke-width=".6"/>
</symbol>`;
/* Vault Edition: obsidian titanium hexagon, bullion filigree */
let beads='',curls='';const hv=[];for(let i=0;i<6;i++)hv.push(P(100,100,80,i/6*Math.PI*2).split(' ').map(Number));
for(let i=0;i<6;i++){const[a,b]=hv[i],[c,d]=hv[(i+1)%6];for(let k=1;k<8;k++){const t=k/8;beads+=`<circle cx="${f1(a+(c-a)*t)}" cy="${f1(b+(d-b)*t)}" r="1.5"/>`}
 const ang=i/6*Math.PI*2,[x,y]=P(100,100,72,ang).split(' ').map(Number),[x2,y2]=P(100,100,62,ang).split(' ').map(Number);
 curls+=`M${P(100,100,72,ang-.12)}Q${x2} ${y2} ${P(100,100,72,ang+.12)}M${x} ${y}L${x2} ${y2}`}
let fac6='';for(let i=0;i<6;i++){const a0=i/6*Math.PI*2,a1=a0+Math.PI/3;fac6+=`<path d="M100 100L${P(100,100,72,a0)}L${P(100,100,72,a1)}Z" fill="#fff" opacity="${i%2?.0:.05}"/>`}
D+=`<symbol id="frv" viewBox="0 0 200 200">
<polygon points="${HEX(94)}" fill="url(#m-ti)" filter="url(#f-deep)" stroke-linejoin="round"/>
<polygon points="${HEX(94)}" fill="url(#p-brush)"/>
<polygon points="${HEX(93)}" fill="none" stroke="url(#m-bull)" stroke-width="2.2"/>
<polygon points="${HEX(86)}" fill="url(#m-ti-in)"/>
<g fill="url(#m-bull)">${beads}</g>
<polygon points="${HEX(74)}" fill="none" stroke="url(#m-bull)" stroke-width="2.6"/>
<polygon points="${HEX(72)}" fill="url(#e-onyx)"/>
${fac6}
<path d="${curls}" fill="none" stroke="url(#m-bull)" stroke-width="1.4" stroke-linecap="round"/>
<polygon points="${HEX(72)}" fill="url(#e-spec)" opacity=".5"/>
<path d="M100 1L107 7L100 14L93 7Z" fill="url(#m-bull)" stroke="#fff" stroke-opacity=".6" stroke-width=".6"/>
</symbol>`;
/* Locked socket */
D+=`<symbol id="frs" viewBox="0 0 200 200">
<circle cx="100" cy="100" r="86" fill="url(#r-sock)"/>
<path d="M${P(100,100,85.5,1.7)}A85.5 85.5 0 0 1 ${P(100,100,85.5,4.6)}" fill="none" stroke="#fff" stroke-opacity=".08" stroke-width="1"/>
<circle cx="100" cy="100" r="76" fill="url(#e-sock)"/>
<circle cx="100" cy="100" r="76" fill="none" stroke="#000" stroke-opacity=".8" stroke-width="2"/>
<circle cx="100" cy="100" r="66" fill="none" stroke="#fff" stroke-opacity=".09" stroke-width="1.2"/>
</symbol>`;
/* sheen clips */
D+=`<clipPath id="cl1"><circle cx="100" cy="100" r="86"/></clipPath><clipPath id="cl2"><polygon points="${OCT(93)}"/></clipPath><clipPath id="cl3"><path d="${SC}"/></clipPath><clipPath id="cl4"><polygon points="${STAR(94,66)}"/></clipPath><clipPath id="cl5">${shp(1.1)}/></clipPath><clipPath id="clv"><polygon points="${HEX(94)}"/></clipPath>`;
if(!document.getElementById('tbsprite')){const sv=document.createElementNS('http://www.w3.org/2000/svg','svg');sv.id='tbsprite';sv.setAttribute('width','0');sv.setAttribute('height','0');sv.setAttribute('aria-hidden','true');sv.style.position='absolute';sv.innerHTML=`<defs>${D}</defs>`;document.body.prepend(sv)}

/* ---------- relief icons (100-unit grid), two tones + lit edge ---------- */
const RL=[
 {f:'url(#r-copper)',a:'#FF7A3D',l:'#3B1606'},
 {f:'url(#r-rose)',a:'#7A0F2E',l:'#2A0410'},
 {f:'url(#r-gold)',a:'#2D4E9E',l:'#3F2604'},
 {f:'url(#r-plat)',a:'#F2A21E',l:'#2C3038'},
 {f:'url(#r-wg)',a:'#FF5A1F',l:'#5A2E00'}
];
const RV={f:'url(#r-bull)',a:'#14161C',l:'#3A2700'};
function ico(k,o){
 const s=`fill="${o.f}" stroke="${o.l}" stroke-opacity=".75" stroke-width="${o.lw}" stroke-linejoin="round" stroke-linecap="round"`;
 const sa=`fill="${o.a}" stroke="${o.l}" stroke-opacity=".75" stroke-width="${o.lw}" stroke-linejoin="round" stroke-linecap="round"`;
 const tube=(d,w,c=o.f)=>`<path d="${d}" fill="none" stroke="${o.l}" stroke-opacity=".55" stroke-width="${w+o.lw}" stroke-linecap="round" stroke-linejoin="round"/><path d="${d}" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"/>`;
 const fl='M50 6C60 26 80 36 80 60A30 30 0 0 1 20 60C20 45 29 36 36 30C36 43 42 50 48 50C45 35 41 22 50 6Z',fli='M50 44C56 54 64 58 64 68A14 14 0 0 1 36 68C36 61 41 57 44 53C46 59 48 61 50 61C50 55 48 50 50 44Z';
 const sflame=(x,y,z,c)=>`<path transform="translate(${x} ${y}) scale(${z})" fill="${c}" d="${fl}"/>`;
 switch(k){
 case 'flame':return `<path ${s} d="${fl}"/><path fill="${o.a}" d="${fli}"/>`;
 case 'bubble':return `<path ${s} d="M16 18H84Q92 18 92 26V60Q92 68 84 68H46L26 86L30 68H16Q8 68 8 60V26Q8 18 16 18Z"/><path fill="none" stroke="${o.a}" stroke-width="8" stroke-linecap="round" d="M26 36H74M26 51H56"/>`;
 case 'target':return `<circle ${s} cx="48" cy="52" r="40"/><circle fill="${o.a}" cx="48" cy="52" r="28"/><circle fill="${o.f}" cx="48" cy="52" r="17"/><circle fill="${o.a}" cx="48" cy="52" r="7"/>`+tube('M48 52L84 16',6)+`<path ${s} d="M78 8L96 4L92 22L84 16Z"/>`;
 case 'crown':return `<path ${s} d="M12 72L6 30L32 48L50 14L68 48L94 30L88 72Z"/><path ${s} d="M12 76H88V88H12Z"/><circle ${s} cx="6" cy="28" r="6"/><circle ${s} cx="50" cy="12" r="6"/><circle ${s} cx="94" cy="28" r="6"/><circle fill="${o.a}" cx="30" cy="62" r="6"/><circle fill="${o.a}" cx="50" cy="58" r="7"/><circle fill="${o.a}" cx="70" cy="62" r="6"/>`;
 case 'eye':return `<path ${s} d="M4 50Q50 2 96 50Q50 98 4 50Z"/><circle fill="${o.a}" cx="50" cy="50" r="21"/><circle fill="${o.l}" cx="50" cy="50" r="9"/><circle fill="#fff" opacity=".9" cx="57" cy="43" r="4.5"/>`;
 case 'compass':return `<circle ${s} cx="50" cy="50" r="42"/><circle fill="none" stroke="${o.l}" stroke-opacity=".35" stroke-width="2" cx="50" cy="50" r="33"/><path ${sa} d="M50 14L62 50H38Z"/><path fill="${o.l}" opacity=".35" d="M50 86L62 50H38Z"/><circle fill="${o.f}" cx="50" cy="50" r="5"/>`;
 case 'bars':return `<rect ${s} x="10" y="56" width="20" height="34" rx="4"/><rect ${sa} x="40" y="34" width="20" height="56" rx="4"/><rect ${s} x="70" y="12" width="20" height="78" rx="4"/>`;
 case 'vinyl':return `<circle ${s} cx="50" cy="50" r="44"/><circle fill="none" stroke="${o.l}" stroke-opacity=".4" stroke-width="2.5" cx="50" cy="50" r="34"/><circle fill="none" stroke="${o.l}" stroke-opacity=".4" stroke-width="2.5" cx="50" cy="50" r="26"/><circle fill="${o.a}" cx="50" cy="50" r="15"/><circle fill="${o.l}" cx="50" cy="50" r="4"/>`;
 case 'mic':return tube('M20 48Q20 76 50 76Q80 76 80 48',7)+tube('M50 76V92M34 92H66',7)+`<rect ${s} x="32" y="6" width="36" height="56" rx="18"/><path stroke="${o.a}" stroke-width="5" stroke-linecap="round" d="M40 22H60M40 34H60M40 46H60"/>`;
 case 'note':return tube('M38 78V24L86 12V66',8)+`<path fill="${o.a}" d="M38 24L86 12V26L38 38Z"/><ellipse ${s} cx="26" cy="78" rx="16" ry="13"/><ellipse ${s} cx="74" cy="66" rx="16" ry="13"/>`;
 case 'search':return tube('M64 64L90 90',13)+`<circle ${s} cx="40" cy="40" r="32"/><circle fill="${o.a}" cx="40" cy="40" r="20"/><path fill="#fff" opacity=".75" d="M28 32A14 14 0 0 1 40 22V28A8 8 0 0 0 34 34Z"/>`;
 case 'moon':return `<path ${s} d="M60 6A44 44 0 1 0 94 66A36 36 0 1 1 60 6Z"/><polygon fill="${o.a}" points="${burst(78,26,10,4,4)}"/><polygon fill="${o.a}" points="${burst(88,48,6,2.5,4)}"/>`;
 case 'sun':{let r='';for(let i=0;i<8;i++){const a=i/8*Math.PI*2;r+=`M${P(50,50,34,a)}L${P(50,50,45,a)}`}return tube(r,7,o.a)+`<circle ${s} cx="50" cy="50" r="24"/>`}
 case 'bolt':return `<path ${s} d="M60 4L16 58H46L36 96L84 38H54L66 4Z"/><path fill="${o.a}" opacity=".85" d="M60 4L46 58H16Z"/>`;
 case 'bell':return `<path ${s} d="M50 10C30 10 24 28 24 44V62L14 76H86L76 62V44C76 28 70 10 50 10Z"/><circle fill="${o.a}" cx="50" cy="85" r="9"/><circle ${s} cx="50" cy="8" r="5"/>`;
 case 'play':return `<circle ${s} cx="50" cy="50" r="42"/><path fill="${o.a}" d="M40 28L74 50L40 72Z"/>`;
 case 'phones':return tube('M18 62V50A32 32 0 0 1 82 50V62',9)+`<rect ${s} x="8" y="52" width="24" height="38" rx="9"/><rect ${s} x="68" y="52" width="24" height="38" rx="9"/><rect fill="${o.a}" x="14" y="60" width="12" height="22" rx="5"/><rect fill="${o.a}" x="74" y="60" width="12" height="22" rx="5"/>`;
 case 'church':return tube('M50 4V20M42 11H58',6)+`<path ${s} d="M18 92V54L50 30L82 54V92Z"/><path ${s} d="M36 46L50 22L64 46Z"/><path fill="${o.a}" d="M40 92V72A10 10 0 0 1 60 72V92Z"/><circle fill="${o.a}" cx="50" cy="54" r="6"/>`;
 case 'book':return `<path ${s} d="M50 22Q30 10 6 16V82Q30 76 50 88Q70 76 94 82V16Q70 10 50 22Z"/><path d="M50 22V86" stroke="${o.l}" stroke-opacity=".5" stroke-width="3"/><path stroke="${o.a}" stroke-width="5" stroke-linecap="round" d="M16 32Q28 28 40 32M16 46Q28 42 40 46M60 32Q72 28 84 32M60 46Q72 42 84 46"/>`;
 case 'bible':return `<rect ${s} x="18" y="8" width="64" height="84" rx="8"/><rect fill="${o.l}" opacity=".35" x="24" y="82" width="58" height="6" rx="2"/><path d="M50 22V62M36 36H64" stroke="${o.a}" stroke-width="8" stroke-linecap="round"/>`;
 case 'heart':return `<path ${s} d="M50 90C50 90 6 62 6 34A21 21 0 0 1 50 24A21 21 0 0 1 94 34C94 62 50 90 50 90Z"/><path fill="${o.a}" d="M50 72C50 72 26 56 26 40A10 10 0 0 1 50 38A10 10 0 0 1 74 40C74 56 50 72 50 72Z"/>`;
 case 'dove':return `<path ${s} d="M8 54C20 46 32 46 42 52L66 14C74 28 74 40 66 50C78 50 88 46 96 38C90 62 72 78 46 76L30 90L32 74C22 70 14 64 8 54Z"/><path fill="${o.a}" d="M42 52L66 14C74 28 74 40 66 50Z" opacity=".9"/><circle fill="${o.l}" cx="22" cy="54" r="3.5"/>`;
 case 'thumb':return `<path ${s} d="M8 44H28V90H8Z"/><path ${s} d="M28 46L46 10C58 10 62 20 58 34L55 42H82C91 42 95 51 91 59L80 84C78 88 74 90 70 90H28Z"/><circle fill="${o.a}" cx="18" cy="80" r="5"/>`;
 case 'mega':return `<path ${s} d="M10 38H32L74 12V88L32 62H10Z"/><path fill="${o.a}" d="M32 62L40 88H54L48 62Z"/>`+tube('M84 34Q94 50 84 66',5,o.a);
 case 'users':return `<circle fill="${o.a}" cx="68" cy="28" r="14"/><path fill="${o.a}" d="M44 80C44 60 54 50 68 50C82 50 94 60 94 80Z"/><circle ${s} cx="36" cy="34" r="16"/><path ${s} d="M6 90C6 68 18 56 36 56C54 56 66 68 66 90Z"/>`;
 case 'star':return `<polygon ${s} points="${burst(50,54,46,20,5)}"/><polygon fill="${o.a}" points="${burst(50,54,20,9,5)}"/>`;
 case 'bookmark':return `<path ${s} d="M22 6H78V94L50 72L22 94Z"/>`+sflame(30,18,.4,o.a);
 case 'ticket':return `<g transform="rotate(-14 50 50)"><path ${s} d="M6 28H94V42A8 8 0 0 0 94 58V72H6V58A8 8 0 0 0 6 42Z"/><path stroke="${o.l}" stroke-opacity=".45" stroke-width="4" stroke-dasharray="6 6" d="M68 30V70"/><polygon fill="${o.a}" points="${burst(36,50,15,6.5,5)}"/></g>`;
 case 'news':return `<rect ${s} x="8" y="14" width="84" height="74" rx="6"/><rect fill="${o.a}" x="18" y="24" width="64" height="14" rx="3"/><path stroke="${o.l}" stroke-opacity=".5" stroke-width="5" stroke-linecap="round" d="M18 50H46M18 62H46M18 74H46"/><rect fill="${o.a}" opacity=".8" x="54" y="48" width="28" height="28" rx="3"/>`;
 case 'pad':return `<path ${s} d="M28 28H72C86 28 96 44 96 62C96 80 84 86 76 78L66 68H34L24 78C16 86 4 80 4 62C4 44 14 28 28 28Z"/><path d="M28 40V58M19 49H37" stroke="${o.a}" stroke-width="6" stroke-linecap="round"/><circle fill="${o.a}" cx="70" cy="42" r="6"/><circle fill="${o.a}" cx="80" cy="54" r="6"/>`;
 case 'bulb':return `<path ${s} d="M50 6C30 6 16 20 16 38C16 54 28 60 34 72H66C72 60 84 54 84 38C84 20 70 6 50 6Z"/><rect ${s} x="34" y="74" width="32" height="18" rx="5"/><path d="M40 44L46 54L50 42L54 54L60 44" fill="none" stroke="${o.a}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/>`;
 case 'cal':return `<rect ${s} x="8" y="16" width="84" height="76" rx="9"/><path fill="${o.a}" d="M8 25A9 9 0 0 1 17 16H83A9 9 0 0 1 92 25V40H8Z"/>`+tube('M30 8V24M70 8V24',6)+`<path d="M32 66L44 78L70 52" fill="none" stroke="${o.a}" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>`;
 case 'scroll':return `<path ${s} d="M24 16H78A10 10 0 0 1 78 36H72V84A10 10 0 0 1 62 94H16A10 10 0 0 1 16 74H24Z"/><path fill="${o.a}" d="M16 74H58V84A10 10 0 0 0 62 94H16A10 10 0 0 1 16 74Z"/><path stroke="${o.a}" stroke-width="5" stroke-linecap="round" d="M34 34H62M34 48H62M34 62H54"/>`;
 case 'torch':return `<path ${s} d="M38 54H62L55 94H45Z"/><rect fill="${o.a}" x="30" y="44" width="40" height="14" rx="4"/>`+`<path transform="translate(26 -2) scale(.48)" ${s} d="${fl}"/>`+sflame(26,-2,.48,'none')+`<path fill="${o.a}" transform="translate(26 -2) scale(.48)" d="${fli}"/>`;
 case 'cake':return `<rect ${s} x="12" y="50" width="76" height="40" rx="7"/><path fill="${o.a}" d="M12 58Q12 50 20 50H80Q88 50 88 58Q82 68 74 60Q68 70 60 60Q54 70 46 60Q40 70 32 60Q26 70 18 60Q14 64 12 58Z"/><rect ${s} x="44" y="24" width="12" height="26" rx="3"/>`+sflame(38,-2,.24,o.a);
 case 'globe':return `<circle ${s} cx="50" cy="50" r="42"/><path fill="${o.a}" d="M30 22C40 26 44 34 38 42C32 48 38 56 30 62C22 58 14 46 16 36C20 30 24 24 30 22ZM58 50C68 46 78 52 80 62C76 74 66 82 58 84C56 74 52 60 58 50Z"/>`;
 case 'pin':return `<path ${s} d="M50 94C50 94 14 58 14 38A36 36 0 0 1 86 38C86 58 50 94 50 94Z"/><circle fill="${o.a}" cx="50" cy="38" r="14"/>`;
 case 'trophy':return tube('M26 24H10Q10 46 30 50M74 24H90Q90 46 70 50',6)+`<path ${s} d="M24 10H76V36A26 26 0 0 1 24 36Z"/><rect ${s} x="42" y="60" width="16" height="16"/><rect fill="${o.a}" x="26" y="76" width="48" height="16" rx="4"/>`;
 }
 return '';
}

/* ---------- badge renderer ---------- */
const POS={1:[65,65,.7],2:[67,67,.66],3:[69,69,.62],4:[72,72,.56],5:[79,74,.42],v:[64,62,.72]};
function badge(b,L,opt={}){
 const v=!!b.once,key=v?'v':L,fr=v?'frv':'fr'+L,cl=v?'clv':'cl'+L,[x,y,z]=POS[key];
 const lab=esc(b.n)+(v?', Vault Edition':', '+TIERS[L-1].lv+' tier');
 if(opt.locked){
  const o={f:'#060A13',a:'#060A13',l:'#000',lw:0};
  return `<svg viewBox="0 0 200 200" role="img" aria-label="${esc(b.n)}, not earned yet"><use href="#frs"/><g transform="translate(65 67) scale(.7)" opacity=".9">${ico(b.i,{f:'#2A3554',a:'#2A3554',l:'#2A3554',lw:0})}</g><g transform="translate(65 65) scale(.7)">${ico(b.i,o)}</g></svg>`;
 }
 const o=Object.assign({lw:3},v?RV:RL[L-1]);
 const strong=v||L>=4;
 return `<svg viewBox="0 0 200 200" role="img" aria-label="${lab}">${L===5&&!v?`<circle class="aura" cx="100" cy="96" r="99" fill="url(#e-aura)"/>`:''}<use href="#${fr}"/><g filter="url(#f-icon)" transform="translate(${x} ${y}) scale(${z})">${ico(b.i,o)}</g><g clip-path="url(#${cl})"><rect class="sheen${strong?' hi':''}" x="-150" y="-20" width="150" height="240" fill="url(#g-sweep)" transform="skewX(-18)"/></g></svg>`;
}
const wrap=(b,L,opt={})=>`<span class="tilt" data-t="${b.once?5:L}">${badge(b,L,opt)}</span>`;

const C=[
{id:'explore',t:'Explore TORCH',s:'Rewards for clicking around: the biggest driver of page views.',b:[
 {n:'Page Turner',i:'eye',r:'Pages viewed on TORCH',g:[50,250,1000,5000,25000],nw:1},
 {n:'Explorer',i:'compass',r:'Different sections visited (charts, events, Bible, games, news, churches...)',g:[5,10,15,20,'All'],nw:1},
 {n:'Deep Diver',i:'mic',r:'Artist profiles opened',g:[10,50,200,500,1000],nw:1},
 {n:'Song Seeker',i:'note',r:'Song pages opened',g:[10,50,250,1000,5000],nw:1},
 {n:'Genre Hopper',i:'vinyl',r:'Different genre charts browsed',g:[3,6,10,15,'All'],nw:1},
 {n:'Globetrotter',i:'globe',r:'Country charts browsed',g:[2,5,10,20,30],nw:1},
 {n:'Search Party',i:'search',r:'Searches that end in a click',g:[10,50,200,1000,5000],nw:1}
]},
{id:'charts',t:'Chart days',s:'Bring people back on the days TORCH has something new.',b:[
 {n:'Chart Watcher',i:'bars',r:'Weeks you checked the Hot 100',g:[1,4,12,26,52],nw:1},
 {n:'Chart Night',i:'bell',r:'Thursday 9 PM chart drops you were on TORCH within the hour',g:[1,4,12,26,52],nw:1},
 {n:'Friday Drop',i:'bolt',r:'New Music Fridays you opened New Releases',g:[1,4,12,26,52],nw:1},
 {n:'Early Ear',i:'target',r:'Songs you saved before they hit the Top 10',g:[1,5,25,50,100]},
 {n:'Newshound',i:'news',r:'News stories read',g:[10,50,250,1000,5000],nw:1}
]},
{id:'listen',t:'Listen and watch',s:'Time spent with music, podcasts and church on TORCH.',b:[
 {n:'Watch Party',i:'play',r:'Songs played on TORCH',g:[10,100,500,2000,10000],nw:1},
 {n:'Podcast Pal',i:'phones',r:'Podcast episodes played',g:[1,10,50,200,500],nw:1},
 {n:'In Church',i:'church',r:'Church livestreams watched on TORCH',g:[1,5,20,52,100],nw:1},
 {n:'Show Goer',i:'ticket',r:'Concerts saved or ticket links opened',g:[1,5,20,50,100],nw:1},
 {n:'Hometown',i:'pin',r:'Events browsed in your own state',g:[1,5,20,50,100],nw:1}
]},
{id:'faith',t:'Faith',s:'The Scripture side of TORCH, plus your testimonies.',b:[
 {n:'Testimonies',i:'heart',r:'Testimonies shared',g:[1,5,15,50,100]},
 {n:'Encourager',i:'dove',r:'Hearts your testimonies received',g:[10,50,250,1000,5000]},
 {n:'Scripture Seeker',i:'book',r:'Verses opened from a song',g:[10,50,250,1000,5000],nw:1},
 {n:'Through the Word',i:'bible',r:'Bible chapters read in the TORCH Bible (all 1,189 for Pillar)',g:[1,10,100,500,'All'],nw:1},
 {n:'Sermon Notes',i:'scroll',r:'Sermons opened from the Bible or a church page',g:[1,10,50,200,500],nw:1}
]},
{id:'community',t:'Community',s:'Voting, sharing and bringing friends.',b:[
 {n:'Voice',i:'thumb',r:'Up and down votes cast',g:[10,100,500,2000,10000],nw:1},
 {n:'Critic',i:'bubble',r:'Songs rated with flames',g:[1,10,50,200,500]},
 {n:'Messenger',i:'mega',r:'Songs or chart cards shared',g:[1,10,50,200,1000]},
 {n:'Recruiter',i:'users',r:'Friends who joined with your link',g:[1,3,10,25,100]},
 {n:'Superfan',i:'star',r:'Artists followed',g:[5,25,100,250,500]},
 {n:'Crate Digger',i:'bookmark',r:'Songs saved',g:[10,50,250,1000,5000]}
]},
{id:'games',t:'Games',s:'Bible Trivia, Weekly 10, Higher or Lower, Guess the Artist and Manna Catch.',b:[
 {n:'Game On',i:'pad',r:'Games played',g:[1,25,100,500,2000]},
 {n:'Trivia Titan',i:'bulb',r:'Right answers in Bible Trivia',g:[10,100,500,2000,10000],nw:1},
 {n:'Champion',i:'crown',r:'Weekly No. 1 finishes on a game board',g:[1,3,10,25,52]},
 {n:'Hall of Fame',i:'trophy',r:'Weeks on a game Top 10 board',g:[1,5,20,50,100]}
]},
{id:'streaks',t:'Streaks and loyalty',s:'Coming back again and again.',b:[
 {n:'On Fire',i:'flame',r:'Days in a row on TORCH',g:[3,7,30,100,365]},
 {n:'Every Sunday',i:'cal',r:'Sundays in a row on TORCH',g:[4,10,26,52,104]},
 {n:'Night Owl',i:'moon',r:'Late-night visits (midnight to 4 AM)',g:[1,5,25,100,365],nw:1},
 {n:'Early Bird',i:'sun',r:'Early-morning visits (5 to 7 AM)',g:[1,5,25,100,365],nw:1},
 {n:'Anniversary',i:'cake',r:'Years as a My TORCH member',g:['1','2','3','5','10'],nw:1}
]},
{id:'special',t:'One-time honors',s:'No levels: you have it or you don\u2019t.',b:[
 {n:'Founding Member',i:'torch',r:'Joined during the TORCH beta. Never offered again.',g:[0,0,0,0,0],once:5},
 {n:'Light Bearer',i:'torch',r:'Reached Pillar of Fire on 10 different badges.',g:[0,0,0,0,0],once:5,nw:1}
]}
];

const ALL=C.flatMap(c=>c.b);
/* ---------- progress: how far a member is on each badge ---------- */
const ALLN={'Explorer':25,'Genre Hopper':20,'Through the Word':1189};
const goalN=(b,g)=>g==='All'?ALLN[b.n]:+g;
/* Not counted yet: shown as "Counting starts soon" (no referral links, early-save checks or game-board history yet). */
const SOON=new Set(['Early Ear','Recruiter','Trivia Titan','Champion','Hall of Fame']);
function local(){try{return JSON.parse(localStorage.getItem('torch-bd')||'{}')}catch(_){return {}}}
const streak=(days,step)=>{if(!days||!days.length)return 0;const t=days.map(d=>Date.parse(d+'T12:00:00Z')).sort((a,b)=>a-b);let best=1,cur=1;for(let i=1;i<t.length;i++){const g=Math.round((t[i]-t[i-1])/864e5);if(g===step)cur++;else if(g>0)cur=1;best=Math.max(best,cur)}return best};
function values(p,s,L){
 const n=(L&&L.n)||{},S=(L&&L.s)||{},len=k=>(S[k]||[]).length,v={};
 const yrs=p&&p.created_at?Math.floor((Date.now()-Date.parse(p.created_at))/(365.25*864e5)):0;
 Object.assign(v,{'Page Turner':n.page,'Explorer':len('sec'),'Deep Diver':n.artist,'Song Seeker':n.song,'Genre Hopper':len('genre'),'Globetrotter':len('country'),'Search Party':n.search,
  'Chart Watcher':len('week'),'Chart Night':len('cnight'),'Friday Drop':len('fri'),'Newshound':n.news,'Watch Party':n.play,'Podcast Pal':n.pod,'In Church':n.live,'Show Goer':n.tix,'Hometown':n.events,
  'Scripture Seeker':n.verse,'Through the Word':len('ch'),'Sermon Notes':n.sermon,'Messenger':n.share,'On Fire':streak(S.day,1),'Every Sunday':streak((S.day||[]).filter(d=>new Date(d+'T12:00:00Z').getUTCDay()===0),7),
  'Night Owl':len('owl'),'Early Bird':len('bird'),'Anniversary':yrs,
  'Testimonies':s.testimonies,'Encourager':s.hearts,'Voice':s.votes,'Critic':s.reviews,'Superfan':s.follows,'Crate Digger':s.saved,'Game On':s.games});
 for(const k in v)v[k]=+v[k]||0;
 return v}
function levels(p,s,L){
 const v=values(p,s,L),out=[];let pillars=0;
 ALL.forEach(b=>{if(b.once)return;const x=v[b.n]||0;let lv=0;b.g.forEach((g,i)=>{if(x>=goalN(b,g))lv=i+1});if(lv===5)pillars++;
  const nx=lv<5?goalN(b,b.g[lv]):0;out.push({b,lv,x,nx,soon:SOON.has(b.n)})});
 const fm=p&&p.created_at&&p.created_at<'2027-04-01';
 out.push({b:ALL.find(b=>b.n==='Founding Member'),lv:fm?5:0,x:fm?1:0,nx:0,once:1});
 out.push({b:ALL.find(b=>b.n==='Light Bearer'),lv:pillars>=10?5:0,x:pillars,nx:10,once:1});
 return out}
const pct=r=>r.nx?Math.min(100,Math.round(r.x/r.nx*100)):100;
const sock=r=>`<span class="tilt" title="${esc(r.b.n)}: not earned yet">${badge(r.b,1,{locked:1})}</span>`;
const nextTxt=r=>r.soon?'Counting starts soon':r.once?(r.b.n==='Light Bearer'?`${r.x} of 10 badges at Pillar of Fire`:'Only for members who joined in the beta'):r.lv===5?'Every level earned':`${full(r.x)} of ${full(r.nx)} to ${TIERS[r.lv].lv}`;

/* ---------- profile shelf ---------- */
function mount(el,p,s,own){
 if(!el)return;s=s||{};const L=own?local():(s.local||null);const R=levels(p,s,L);
 const got=R.filter(r=>r.lv>0).sort((a,b)=>b.lv-a.lv||(a.once?-1:1));
 const near=own?R.filter(r=>r.lv<5&&!r.once&&!r.soon&&r.x>0).sort((a,b)=>pct(b)-pct(a)).slice(0,3):[];
 const tile=r=>`<li class="bdt${r.lv?'':' bdl'}">${r.lv?wrap(r.b,r.once?5:r.lv):sock(r)}<b>${esc(r.b.n)}</b><span>${r.once?(r.lv?'Vault Edition':'One-time honor'):r.lv?TIERS[r.lv-1].lv:'Not earned yet'}</span>${own||r.lv<5?`<small>${esc(nextTxt(r))}</small>`:''}${!r.lv||r.lv<5&&!r.once?`<i aria-hidden="true"><em style="width:${pct(r)}%"></em></i>`:''}</li>`;
 el.innerHTML=`<div class="bdh"><h3 class="sh">Badges</h3><span>${got.length} of ${ALL.length} earned</span></div>
 <div class="bdrow">${got.length?got.map(r=>wrap(r.b,r.once?5:r.lv)).join(''):''}${got.length<6?R.filter(r=>!r.lv&&!r.soon).slice(0,6-got.length).map(sock).join(''):''}</div>
 ${near.length?`<div class="bdnext">${near.map(r=>`<div>${esc(r.b.n)} · ${esc(nextTxt(r))}<i><em style="width:${pct(r)}%"></em></i></div>`).join('')}</div>`:''}
 <details class="bdall"><summary>See all ${ALL.length} badges</summary>
 ${C.map(c=>`<h4>${esc(c.t)}</h4><ul class="bdg">${c.b.map(b=>tile(R.find(r=>r.b===b))).join('')}</ul>`).join('')}
 ${own?'<p class="note">Page, song, Bible and visit counts are kept on this device for now. Ratings, votes, saves, follows, testimonies and games come from your account. None of this ever changes a chart rank.</p>':''}</details>`;
}
/* ---------- tilt + light sweep ---------- */
const still=matchMedia('(prefers-reduced-motion: reduce)');let cur=null;
document.addEventListener('pointermove',e=>{if(still.matches)return;const t=e.target.closest&&e.target.closest('.bdrow .tilt,.bdg .tilt');
 if(cur&&cur!==t){cur.style.transform='';cur=null}if(!t)return;cur=t;const r=t.getBoundingClientRect(),px=(e.clientX-r.left)/r.width-.5,py=(e.clientY-r.top)/r.height-.5,m=(+t.dataset.t||1)>=4?16:10;
 t.style.transform=`perspective(600px) rotateX(${(-py*m).toFixed(2)}deg) rotateY(${(px*m).toFixed(2)}deg) scale(1.06)`},{passive:true});
window.TorchBadges={mount,levels,badge,list:ALL};
})();
