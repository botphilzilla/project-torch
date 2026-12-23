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
