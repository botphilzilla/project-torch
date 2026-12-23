from kid import *; from items import *
import json,sys
U=128; which=sys.argv[1]; os.makedirs('out/f',exist_ok=True)
s=reset(); studio(); el=math.radians(6)
def ocam(cx,cz,w,h,u=U):
    d=12; c=cam((cx,-d*math.cos(el),cz+d*math.sin(el)),(cx,0,cz),ortho=max(w,h)/u); return c
meta={}
if which in V:
    w,h=256,304; ocam(0,1.12,w,h); M=mats(which); fr=[]
    seq=[('idle',i/8,0) for i in range(8)]+[('run',i/10,.75) for i in range(10)]+[('cheer',i/5,0) for i in range(5)]+[('hit',0,0)]
    for i,(m,t,y) in enumerate(seq):
        R,z=kid(which,M,m,t,y); fr.append([round((math.sin(y)*math.sin(.16)*1.92 if m=='run' else 0),3),round(z,3)]); render(f'out/f/{which}_{i:02d}.png',w,h); clear(R)
    json.dump(fr,open(f'out/{which}.json','w'))
elif which in('items','ui'):
    ocam(0,.22,200,150)
    for i in range(0 if which=='ui' else 5): b=basket(i); render(f'out/f/basket_{i:02d}.png',200,150); clear(b)
    def seq(name,mk,n,rot,sz,sc,cz=0):
        if which=='ui' and name not in('heart','star','staroff'): return
        o=C.scene.camera; D.objects.remove(o); ocam(0,cz,sz,sz,sz/2.3); f=None
        for i in range(n):
            if f is None or name in('quail','heart'):
                if f: clear(f)
                f=mk(i/n)
            f.scale=(sc,)*3; f.rotation_euler=rot(2*math.pi*i/n); C.view_layer.update(); render(f'out/f/{name}_{i:02d}.png',sz,sz)
        clear(f)
    seq('manna',lambda t:manna(),16,lambda a:Euler((1.05+.38*math.sin(a),.42*math.cos(a),0)).to_matrix().to_4x4().to_euler(),112,.95)
    seq('quail',lambda t:quail(t),8,lambda a:(.12*math.sin(a),0,.45),144,.82,.1)
    seq('rocka',lambda t:rock(1),14,lambda a:(a,.35*math.sin(a),.5),112,1)
    seq('rockb',lambda t:rock(7),14,lambda a:(.4*math.sin(a),a,.2),112,1)
    seq('jar',lambda t:jar(),8,lambda a:(.18,.12*math.sin(a),.5*math.cos(a)),160,.95)
    seq('heart',lambda t:heart(t<.5),2,lambda a:(0,0,.12),96,1.1); seq('star',lambda t:star(True),1,lambda a:(0,0,.12),200,.98); seq('staroff',lambda t:star(False),1,lambda a:(0,0,.12),200,.98)
elif which=='baskets':
    ocam(0,.22,200,150)
    for st in(1,2,3):
        for i in range(5): b=basket(i,None,st); render(f'out/f/bk{st}_{i:02d}.png',200,150); clear(b)
elif which=='lamb':
    ocam(0,.62,144,144,144/1.75)
    for i in range(14):
        R=lamb('run' if i<8 else 'idle',i/8 if i<8 else (i-8)/6); R.rotation_euler=(0,0,.95 if i<8 else .45); render(f'out/f/lamb_{i:02d}.png',144,144); clear(R)
elif which=='medals':
    ocam(0,.08,176,176,176/2.3)
    for i,k in enumerate(('bronze','silver','gold')): R=medal(k); R.rotation_euler=(0,0,.12); render(f'out/f/medal_{i:02d}.png',176,176); clear(R)
elif which=='cloud':
    m=mat('c','#ffffff',.9,sss=.6)
    for i,(sd,w) in enumerate(((1,1.5),(4,1.15),(9,1.7))):
        r=random.Random(sd); R=empty(); ocam(0,.32,384,192,384/4.2) if i==0 else None
        for k in range(26):
            x=r.uniform(-1,1); h=(1-x*x)**.5; q=r.uniform(.2,.42)*(.55+.6*h); ball((x*w,r.uniform(-.25,.25),.0+r.uniform(0,.62)*h),(q*1.15,q,q),m,R,seg=28,rings=18)
        render(f'out/f/cloud_{i:02d}.png',384,192); clear(R)
elif which=='logo':
    fnt=D.fonts.load('/tmp/art/lilita.ttf')
    f1=mat('f1','#fff3cf',.25,coat=.8); stripes_=None
    def grad(name,a,b,lo,hi):
        m=mat(name,a,.22,coat=1); nt=m.node_tree; g=nt.nodes.new('ShaderNodeNewGeometry'); sp=nt.nodes.new('ShaderNodeSeparateXYZ'); mr=nt.nodes.new('ShaderNodeMapRange'); r=nt.nodes.new('ShaderNodeValToRGB')
        mr.inputs['From Min'].default_value=lo; mr.inputs['From Max'].default_value=hi; r.color_ramp.elements[0].color=hexc(b); r.color_ramp.elements[1].color=hexc(a); nt.links.new(g.outputs['Position'],sp.inputs[0]); nt.links.new(sp.outputs[2],mr.inputs[0]); nt.links.new(mr.outputs[0],r.inputs[0]); nt.links.new(r.outputs[0],nt.nodes['Principled BSDF'].inputs['Base Color']); nt.links.new(r.outputs[0],nt.nodes['Principled BSDF'].inputs['Emission Color']); nt.nodes['Principled BSDF'].inputs['Emission Strength'].default_value=.28; return m
    out=mat('o','#6b1d52',.35,coat=.6); out2=mat('o2','#ff8a1c',.25,coat=.8)
    def word(txt,z0,size,m,arc):
        xs=[];X=0;obs=[]
        for ch in txt:
            L=[]
            cu=D.curves.new('t','FONT'); cu.body=ch; cu.font=fnt; cu.size=size; cu.extrude=.10; cu.bevel_depth=.045; cu.bevel_resolution=4; cu.offset=-.01; cu.materials.append(m); o=link(D.objects.new('t',cu)); L.append((o,0))
            k=D.curves.new('k','FONT'); k.body=ch; k.font=fnt; k.size=size; k.fill_mode='FRONT' if False else k.fill_mode; ko=D.objects.new('k',k); link(ko); C.view_layer.update(); me=ko.to_mesh(); from shapely.geometry import Polygon; from shapely.ops import unary_union
            P=unary_union([Polygon([(me.vertices[q].co.x,me.vertices[q].co.y) for q in p.vertices]).buffer(.001) for p in me.polygons]); ko.to_mesh_clear(); D.objects.remove(ko)
            for off,ext,yy,mm in((.085,.10,.14,out2),(.165,.16,.34,out)):
                G=P.buffer(off,quad_segs=10); G=G.geoms if hasattr(G,'geoms') else [G]; c2=D.curves.new('b','CURVE'); c2.dimensions='2D'; c2.fill_mode='BOTH'; c2.extrude=ext; c2.bevel_depth=.03; c2.bevel_resolution=4; c2.materials.append(mm)
                for g in G:
                    for ring in [g.exterior]+[r for r in g.interiors if Polygon(r).area>.004]:
                        pt=list(ring.simplify(.002).coords)[:-1]; sp=c2.splines.new('POLY'); sp.points.add(len(pt)-1); sp.use_cyclic_u=True
                        for q,(x,y) in enumerate(pt): sp.points[q].co=(x,y,0,1)
                L.append((link(D.objects.new('b',c2)),yy))
            C.view_layer.update(); w=L[0][0].dimensions.x; bx=min(v[0] for v in L[0][0].bound_box); obs.append((L,X-bx,w)); X+=w+.03*size
        for L,x,w in obs:
            cx=x-X/2; u=(cx+w/2)/(X/2)
            for o,yy in L: o.location=(cx,yy+obs.index((L,x,w))%2*.012,z0-arc*u*u); o.rotation_euler=(math.pi/2,u*arc*.55,0)
    word('MANNA',.62,1.25,grad('g1','#ffffff','#ffd98a',.65,1.5),.16); word('CATCH',-.52,1.38,grad('g2','#ffe14d','#ff7a08',-.5,.5),-.0)
    ocam(0,.42,960,600,960/5.4); render('out/logo.png',960,600)
