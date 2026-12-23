from lib import *
def manna(seed=1):
    R=empty(); m=mat('mn','#fff6e2',.45,sss=.55,coat=.3,bump=.18,bscale=5); h=mat('hon','#ff9f12',.06,sss=.15,coat=1); sp=mat('sp','#e0a050',.6); rm=mat('rm','#ffdf9c',.5,sss=.4)
    N=96;K=28;v=[];f=[]
    for k in range(K+1):
        a=math.pi*k/K; q=math.sin(a)**.55 if 0<k<K else .001; z=math.cos(a); z=math.copysign(abs(z)**.75,z)*.42
        for i in range(N):
            b=2*math.pi*i/N; r=q*(1+.075*abs(math.cos(b*5))**.7*q-.04); v.append((math.cos(b)*r,math.sin(b)*r,z*(1+.10*math.cos(b*10)*q*0)))
    for k in range(K):
        for i in range(N): f.append((k*N+i,k*N+(i+1)%N,(k+1)*N+(i+1)%N,(k+1)*N+i))
    meshobj(v,f,m,R)
    tube([(math.cos(b)*(1.0+.05*abs(math.cos(b*5))),math.sin(b)*(1.0+.05*abs(math.cos(b*5))),0) for b in [2*math.pi*i/80 for i in range(80)]],.07,rm,R,cyc=True)
    top=lambda x,y:.42*(1-min(.98,math.hypot(x,y))**4)**.45
    p=[]
    for i in range(61): 
        u=i/60; y=-.62+1.24*u; hw=.72*math.sqrt(max(0,1-(y/.8)**2)); x=hw*math.sin(u*math.pi*9); p.append((x,y,top(x,y)+.015))
    for sg in (1,-1): tube([(x,y,z*sg) for x,y,z in p],.055,h,R)
    r=random.Random(seed)
    for sg in(1,-1):
        for i in range(12):
            a=r.uniform(0,6.28); q=r.uniform(.2,.8); x,y=math.cos(a)*q,math.sin(a)*q; ball((x,y,sg*(top(x,y)+.01)),(.05,.035,.03),sp,R,rot=(0,0,a),seg=12,rings=8)
    return R
def quail(f):
    R=empty(); b=mat('qb','#ffb41f',.3,metal=.35,coat=.6,col2='#ff8f12',nscale=2,bump=.25,bscale=10); l=mat('ql','#ffe79a',.4,sss=.2); w=mat('qw','#ff7a14',.35,metal=.35,coat=.5); e=mat('e','#1b0d0a',.08,coat=1); hi=mat('h','#ffffff',.3,emit=1.2); bk=mat('bk','#ff5a1f',.35,coat=.5)
    ball((0,0,0),(.62,.78,.6),b,R); ball((0,-.18,-.12),(.5,.62,.48),l,R)
    H=empty(R,(0,-.62,.52)); ball((0,0,0),(.42,.4,.4),b,H); ball((0,-.12,-.1),(.31,.3,.27),l,H)
    for s in(-1,1): ball((s*.19,-.31,.07),(.085,.06,.115),e,H,rot=(0,0,s*.4)); ball((s*.17,-.365,.12),(.032,.02,.036),hi,H)
    ball((0,-.42,-.06),(.09,.16,.065),bk,H)
    tube([(0,-.05,.36),(0,-.1,.62),(0,-.3,.74)],[.035,.05,.03],w,H); ball((0,-.32,.7),(.075,.075,.1),w,H)
    an=math.sin(f*2*math.pi)*.75+.15
    for s in(-1,1):
        W=empty(R,(s*.46,.05,.2),(0,-s*an,0))
        for i in range(4): ball((s*(.38+.05*i),.0+i*.17,0),(.56-.06*i,.17,.055),w if i%2 else b,W,rot=(0,0,s*(.1+i*.22)))
    for i in(-1,0,1): ball((i*.13,.85,.12),(.1,.36,.05),w,R,rot=(.35,0,-i*.35))
    return R
def rock(seed):
    R=empty(); m=mat('rk','#7d7391',.8,bump=.6,bscale=6,col2='#4c4260',nscale=3)
    import bmesh; r=random.Random(seed); bm=bmesh.new()
    for i in range(24):
        d=Vector((r.gauss(0,1),r.gauss(0,1),r.gauss(0,1))).normalized()*r.uniform(.85,1.05); bm.verts.new((d.x,d.y,d.z*.88))
    bmesh.ops.convex_hull(bm,input=bm.verts[:]); me=D.meshes.new('r'); bm.to_mesh(me); bm.free(); o=link(D.objects.new('r',me),R); me.materials.append(m)
    mod(o,'BEVEL',width=.07,segments=3,limit_method='NONE'); return R
def jar():
    R=empty(); g=mat('g','#ffb41f',.2,metal=.45,coat=.4); g2=mat('g2','#ff8a1f',.3,metal=.6); bl=mat('bl','#2f7bff',.05,coat=1,sss=.2); mn=mat('mm','#fff4d8',.5,sss=.4)
    lathe([(.0,-.9),(.34,-.9),(.4,-.84),(.36,-.76),(.6,-.5),(.74,-.15),(.7,.2),(.48,.46),(.36,.56),(.36,.7),(.5,.8),(.52,.86),(.44,.88),(.32,.74),(.3,.6)],g,R)
    for z,r in((-.02,.745),(.3,.63)): tube([(math.cos(b)*r,math.sin(b)*r,z) for b in [2*math.pi*i/32 for i in range(32)]],.045,g2,R,cyc=True)
    for s in(-1,1): tube([(s*.42,0,.66),(s*.85,0,.7),(s*.92,0,.3),(s*.66,0,.12)],.065,g2,R)
    for i in range(7):
        a=-math.pi/2+(i-3)*.52; ball((math.cos(a)*.7,math.sin(a)*.7,.14),(.09,.09,.1),bl,R)
    r=random.Random(2)
    for i in range(14): a=r.uniform(0,6.28);q=r.uniform(0,.3); ball((math.cos(a)*q,math.sin(a)*q,.88+.14*(1-q*3)),.13,mn,R,seg=20,rings=12)
    return R
def heart(on=True):
    R=empty(); m=mat('ht','#ff2f55' if on else '#3a3560',.18,coat=1,sss=.15 if on else 0); v=[];f=[];N=64;K=16
    pt=lambda t:(16*math.sin(t)**3/16,(13*math.cos(t)-5*math.cos(2*t)-2*math.cos(3*t)-math.cos(4*t))/16+.08)
    for k in range(K+1):
        a=math.pi*k/K; q=math.sin(a)**.62 if 0<k<K else 0.001
        for i in range(N): x,z=pt(2*math.pi*i/N); v.append((x*q,-math.cos(a)*.42,z*q))
    for k in range(K):
        for i in range(N): f.append((k*N+i,k*N+(i+1)%N,(k+1)*N+(i+1)%N,(k+1)*N+i))
    meshobj(v,f,m,R); return R
def star(on=True):
    R=empty(); m=mat('st','#ffbe12' if on else '#c9a987',.22,coat=.9); import bmesh; bm=bmesh.new()
    P=[(math.sin(i*math.pi/5)*(1 if i%2==0 else .54),math.cos(i*math.pi/5)*(1 if i%2==0 else .54)) for i in range(10)]
    a=[bm.verts.new((x,-.12,z)) for x,z in P]; b=[bm.verts.new((x,.12,z)) for x,z in P]; c=bm.verts.new((0,-.34,0)); d=bm.verts.new((0,.34,0))
    for i in range(10): j=(i+1)%10; bm.faces.new((a[i],a[j],c)); bm.faces.new((b[j],b[i],d)); bm.faces.new((a[j],a[i],b[i],b[j]))
    me=D.meshes.new('s'); bm.to_mesh(me); bm.free(); o=link(D.objects.new('s',me),R); me.materials.append(m); mod(o,'BEVEL',width=.13,segments=5,limit_method='NONE'); smooth(o); return R

def lamb(mode,t):
    R=empty(); w=mat('wool','#fff7ea',.95,sheen=.5,bump=.35,bscale=22); f=mat('lf','#e9b79a',.55,sss=.2); e=mat('e','#1b0d0a',.08,coat=1); hi=mat('h','#ffffff',.3,emit=1.2); hf=mat('hf','#5b3426',.6); pk=mat('pk','#f0797a',.5); bl=mat('bl','#ffb726',.25,coat=.8); rb=mat('rb','#d8432f',.7)
    a=2*math.pi*t; bob=.07*abs(math.sin(a)) if mode=='run' else .015*math.sin(a)
    for sx in(-1,1):
        for fy in(-1,1):
            q=math.sin(a+(math.pi if fy>0 else 0))*.2 if mode=='run' else 0; l=max(0,math.cos(a+(math.pi if fy>0 else 0)))*.14 if mode=='run' else 0
            tube([(sx*.2,fy*.3,.42+bob),(sx*.2,fy*.3+q*.5,.25+l*.5),(sx*.2,fy*.3+q,.1+l)],[.1,.085,.075],f,R); ball((sx*.2,fy*.3+q,.07+l),(.085,.1,.07),hf,R)
    B=empty(R,(0,0,.62+bob)); ball((0,.02,0),(.42,.52,.38),w,B); r=random.Random(4)
    for i in range(70):
        th=r.uniform(0,6.283); z=r.uniform(-.85,1); q=math.sqrt(1-z*z); ball((q*math.cos(th)*.41,.02+q*math.sin(th)*.51,z*.36),r.uniform(.1,.15),w,B,seg=16,rings=10)
    ball((0,.6,.1),(.1,.14,.1),w,B)
    H=empty(B,(0,-.5,.36),(0,.1*math.sin(a) if mode!='run' else 0,0)); ball((0,-.06,0),(.27,.29,.27),f,H)
    for i in range(16): th=r.uniform(0,6.28); q=r.uniform(0,.2); ball((q*math.cos(th),.03+q*math.sin(th)*.8,.22-q*.3),.1,w,H,seg=16,rings=10)
    for s in(-1,1):
        ball((s*.33,.02,.05),(.16,.06,.085),f,H,rot=(0,s*.45,0)); ball((s*.34,-.03,.045),(.1,.03,.05),pk,H,rot=(0,s*.45,0))
        ball((s*.125,-.305,.04),(.052,.035,.075),e,H); ball((s*.115,-.335,.07),(.018,.012,.02),hi,H)
    ball((0,-.35,-.06),(.04,.025,.026),pk,H)
    tube([(math.cos(b)*.27,-.36+math.sin(b)*.2,.14+.06*math.sin(b)) for b in [2*math.pi*i/20 for i in range(20)]],.035,rb,B,cyc=True); ball((0,-.6,.06),(.075,.07,.08),bl,B)
    return R
def medal(k):
    c={'bronze':('#d9783a','#ffb27a','#8c3f16'),'silver':('#c4cfe6','#ffffff','#7484ab'),'gold':('#ffbe1a','#ffe88a','#c26a05')}[k]
    R=empty(); m=mat('m',c[0],.25,metal=.25,coat=.9); m2=mat('m2',c[1],.22,metal=.15,coat=.9); m3=mat('m3',c[2],.4); rb=mat('rb',{'bronze':'#1f8f9b','silver':'#6a3fa0','gold':'#e0314f'}[k],.7,bump=.15,bscale=40); rb2=mat('rb2','#fff0cf',.7)
    for s in(-1,1):
        for w,mm,y in((.3,rb,.12),(.1,rb2,.09)): o=ball((s*.3,y,.78),(w*.6,.03,.52),mm,R,rot=(0,s*.42,0),seg=4,rings=2) if False else meshobj([(s*.05-w*.55,y,.25),(s*.05+w*.55,y,.25),(s*.55+w*.55,y,1.15),(s*.55-w*.55,y,1.15)],[(0,1,2,3)],mm,R,False); mod(o,'SOLIDIFY',thickness=.04)
    D_=empty(R,(0,0,-.2),(math.pi/2,0,0)); lathe([(0,-.1),(.68,-.1),(.76,-.04),(.76,.06),(.68,.12),(.6,.1),(.57,.05),(0,.05)],m,D_); lathe([(.0,.055),(.55,.055)],m3,D_)
    if k=='bronze':
        lathe([(.2,-.22),(.27,-.18),(.36,.1),(.4,.12)],m2,R,loc=(0,-.12,-.24),sy=.3); [ball((x,-.16,z),(.12,.06,.09),m2,R) for x,z in((-.2,-.06),(0,.0),(.2,-.06),(0,-.1))]
    elif k=='silver':
        for s in(-1,1): tube([(s*.1,-.1,-.62),(s*.4,-.13,-.5),(s*.46,-.13,-.1),(s*.3,-.1,.2)],[.03,.045,.045,.02],m2,R); [ball((s*(.44-.05*abs(i-1.5)),-.15,-.5+i*.19),(.1,.04,.055),m2,R,rot=(0,-s*.8,0)) for i in range(4)]
        S=star(True); S.parent=R; S.location=(0,-.1,-.2); S.scale=(.27,)*3
        for o in S.children: o.data.materials.clear(); o.data.materials.append(m2)
    else:
        S=empty(R,(0,-.12,-.24)); ball((0,0,0),(.2,.08,.2),m2,S)
        for i in range(12): a=i*math.pi/6; tube([(math.cos(a)*.27,0,math.sin(a)*.27),(math.cos(a)*(.46 if i%2 else .4),0,math.sin(a)*(.46 if i%2 else .4))],[.04,.015],m2,S)
    return R
