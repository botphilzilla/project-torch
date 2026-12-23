from lib import *
import sys,json
mood=sys.argv[1]; W,H=int(sys.argv[2]),int(sys.argv[3])
P=dict(
 dawn=dict(fog='#f7b7a0',f=.80,w='#b9a3e6',ws=.55,sun=(68,0,-62),sp=3.6,sc='#ffb877',fire=1.0),
 day=dict(fog='#bfe6f2',f=.62,w='#9fd4ff',ws=.75,sun=(42,0,-38),sp=4.2,sc='#fff0cf',fire=.25),
 dusk=dict(fog='#f2715a',f=.78,w='#a06adf',ws=.5,sun=(72,0,58),sp=3.4,sc='#ff8a45',fire=1.4),
 night=dict(fog='#3a3a8c',f=.72,w='#3f55c8',ws=.42,sun=(48,0,35),sp=.75,sc='#8fb2ff',fire=2.6))[mood]
s=reset(); world(P['w'],P['ws'])
def fog(m,near=16,far=120,k=1):
    nt=m.node_tree; out=[n for n in nt.nodes if n.type=='OUTPUT_MATERIAL'][0]; b=nt.nodes['Principled BSDF']; e=nt.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value=hexc(P['fog']); e.inputs[1].default_value=1
    cd=nt.nodes.new('ShaderNodeCameraData'); mr=nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value=near; mr.inputs['From Max'].default_value=far; mr.inputs['To Max'].default_value=P['f']*k; mr.interpolation_type='SMOOTHERSTEP' if False else 'LINEAR'
    mx=nt.nodes.new('ShaderNodeMixShader'); nt.links.new(cd.outputs['View Distance'],mr.inputs[0]); nt.links.new(mr.outputs[0],mx.inputs[0]); nt.links.new(b.outputs[0],mx.inputs[1]); nt.links.new(e.outputs[0],mx.inputs[2]); nt.links.new(mx.outputs[0],out.inputs[0]); return m
F=lambda *a,**k:fog(mat(*a,**k))
def ridge(x,y,sc,o=5): 
    v=0;a=1;f=1/sc
    for i in range(o): v+=a*(1-abs(noise.noise(Vector((x*f,y*f,i*7.3))))*2)**2; a*=.48; f*=2.05
    return v
def gz(x,y):
    d=max(0,min(1,(y-1)/14)); d=d*d*(3-2*d)
    a=.5*(math.sin(x*.16+y*.09+1)+math.sin(x*.07-y*.13+2.2)); cr=(1-abs(math.sin(x*.075+y*.055+noise.noise(Vector((x*.05,y*.05,0)))*1.2)))**1.6
    side=max(0,(abs(x)-5)/9)**1.3*1.0
    return d*(.55*a+cr*1.5*min(1,y/25))+side*min(1,(y+12)/10)*.8+noise.noise(Vector((x*.35,y*.35,3)))*.07
def grid(x0,x1,y0,y1,nx,ny,fn,m,yp=1):
    v=[];f=[]
    for j in range(ny+1):
        t=(j/ny)**yp; y=y0+(y1-y0)*t
        for i in range(nx+1):
            x=x0+(x1-x0)*i/nx; v.append((x,y,fn(x,y)))
    for j in range(ny):
        for i in range(nx): q=j*(nx+1)+i; f.append((q,q+1,q+nx+2,q+nx+1))
    return meshobj(v,f,m)
sand=mat('sand','#f0b364',.9,col2='#dc9248',nscale=.35)
nt=sand.node_tree; tc=nt.nodes.new('ShaderNodeTexCoord'); wv=nt.nodes.new('ShaderNodeTexWave'); wv.inputs['Scale'].default_value=.62; wv.inputs['Distortion'].default_value=9; wv.inputs['Detail'].default_value=2; wv.inputs['Detail Scale'].default_value=.7; wv.bands_direction='Y'
n2=nt.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value=18; ad=nt.nodes.new('ShaderNodeMath'); ad.operation='MULTIPLY_ADD'; ad.inputs[1].default_value=.35
bp=nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value=.3; bp.inputs['Distance'].default_value=.16
nt.links.new(tc.outputs['Object'],wv.inputs['Vector']); nt.links.new(tc.outputs['Object'],n2.inputs['Vector']); nt.links.new(n2.outputs[0],ad.inputs[0]); nt.links.new(wv.outputs['Fac'] if 'Fac' in wv.outputs else wv.outputs[1],ad.inputs[2]); nt.links.new(ad.outputs[0],bp.inputs['Height']); nt.links.new(bp.outputs[0],nt.nodes['Principled BSDF'].inputs['Normal'])
fog(sand,18,90,.9)
grid(-34,34,-13,75,260,300,gz,sand,1.6)
rock1=fog(mat('m1','#c4593c',.9,col2='#8d3a3c',nscale=.25,bump=.8,bscale=1.1),30,150); rock2=fog(mat('m2','#a8506a',.9,col2='#7a3a66',nscale=.12,bump=.8,bscale=.6),30,190,1.02)
def mt(cy,amp,sc,w,cx=None,seed=0):
    def fn(x,y):
        e=max(0,1-((y-cy)/w)**2); g=1 if cx is None else .28+.72*min(1,(abs(x-cx)/22))**1.2
        r=ridge(x+seed,y,sc)/1.9; r=r*.75+.25*math.floor(r*7)/7
        return -2+amp*g*e**.7*r
    return fn
grid(-60,60,62,98,260,70,mt(80,20,17,18,0,11),rock1)
grid(-110,110,105,165,260,60,mt(135,44,38,30,4,57),rock2)
# --- props
wood=F('wood','#7a4522',.8,col2='#54301a',nscale=6,bump=.4,bscale=20); rope=F('rope','#d9b27a',.9)
fires=[]
def tent(x,y,sc,rot,c1,c2,lit=True):
    z=gz(x,y); R=empty(None,(x,y,z-.05),(0,0,rot),sc)
    cl=mat('cl',c1,.9,bump=.35,bscale=30); stripes(cl,1,[(-1.6,c1),(-1.1,c2),(-.95,c1),(-.4,c2),(-.1,c1),(.5,c2),(.65,c1),(1.2,c2),(1.4,c1)]); fog(cl)
    prof=lambda u:2.0*(1-abs(u)**.82)+.0
    v=[];f=[];nu=40;nv=26
    for j in range(nv+1):
        t=j/nv; y0=-1.5+3*t; sag=.16*math.sin(t*math.pi)
        for i in range(nu+1):
            u=-1+2*i/nu; v.append((u*1.75*(1+.05*math.sin(t*9)),y0,max(0,prof(u)-sag*(1-abs(u))+.03*math.sin(t*20)*abs(u))))
    for j in range(nv):
        for i in range(nu): q=j*(nu+1)+i; f.append((q,q+1,q+nu+2,q+nu+1))
    o=meshobj(v,f,cl,R); mod(o,'SOLIDIFY',thickness=.05)
    inn=mat('in','#ff9c3c' if lit else '#3a1c22',.9,emit=(.42*P['fire'] if lit else 0)); fog(inn)
    meshobj([(-1.7,.9,0),(1.7,.9,0),(0,.9,1.9)],[(0,1,2)],inn,R,False)
    fl=F('fl',c1,.9,bump=.3,bscale=30)
    for sd in(-1,1):
        pts=[(sd*1.72,-1.48,0)]+[(sd*1.72*q,-1.5,prof(q)-.02) for q in [.85,.7,.55,.4,.25,.12,.03]]+[(sd*.3,-1.62,1.05),(sd*.62,-1.7,.55),(sd*.72,-1.72,0)]
        o=meshobj(pts,[tuple(range(len(pts)))],fl,R,False); mod(o,'SOLIDIFY',thickness=.05)
    for sd in(-1,1): tube([(0,-1.6,1.9),(sd*.3,-1.66,1.05),(sd*.62,-1.74,.55),(sd*.72,-1.76,0)],.05,F('fb',c2,.8),R,res=4)
    for yy in(-1.5,1.5): tube([(-.12,yy,2.35),(.0,yy,1.9),(.06,yy,1.6)],.05,wood,R,res=4)
    for sd in(-1,1):
        for yy in(-1.4,1.3): tube([(sd*.9,yy,1.0),(sd*2.0,yy-.1,.45),(sd*2.7,yy-.2,.02)],.018,rope,R,res=3); 
    if lit and y<26: 
        p=point((x+math.sin(rot)*1.0,y-1.9*sc,z+.7*sc),38*P['fire']*sc*sc,'#ff9a3c',.3)
def palm(x,y,sc,rot,h=5.2):
    R=empty(None,(x,y,gz(x,y)-.1),(0,0,rot),sc); tr=F('tr','#9a6236',.9,col2='#6e4224',nscale=3,bump=.4,bscale=9)
    N=22; P0=[(.9*(i/N)**2,0,h*i/N) for i in range(N+1)]
    for i in range(N): a=P0[i]; ball(a,(.2-.07*i/N,.2-.07*i/N,.17),tr,R,seg=14,rings=8)
    top=Vector(P0[-1]); g1=F('g1','#3f9b46',.6,col2='#6cbf3f',nscale=1.2); g2=F('g2','#2c7a45',.6); date=F('dt','#d9691f',.4)
    rnd=random.Random(int(x*10))
    for k in range(13):
        az=k*2.399; el=rnd.uniform(.1,.9) if k<9 else rnd.uniform(-.2,.2); L=rnd.uniform(2.1,2.7); v=[];f=[]
        def pt(t): return Vector((math.cos(az)*L*t*(math.cos(el)+.12),math.sin(az)*L*t*(math.cos(el)+.12),math.sin(el)*L*t*1.1-1.75*t*t))
        tube([top+pt(q/6) for q in range(7)],[.05,.045,.04,.035,.03,.02,.01],g2,R,res=3)
        n=20
        for i in range(2,n+1):
            t=i/n; p=top+pt(t); d=(pt(t)-pt(t-.05)).normalized(); sd=d.cross(Vector((0,0,1))).normalized(); l=.75*math.sin(math.pi*min(1,t*.86+.1))+.06
            for sg in(-1,1):
                e=p+sd*sg*l+d*l*.55+Vector((0,0,-l*.42)); w=d*.055; b=len(v); v+=[tuple(p-w),tuple(p+w),tuple(e)]; f.append((b,b+1,b+2))
        meshobj(v,f,g1 if k%2 else g2,R,False)
    for i in range(16): ball(top+Vector((rnd.uniform(-.3,.3),rnd.uniform(-.35,.1),rnd.uniform(-.55,-.15))),.085,date,R,seg=10,rings=6)
def torch(x,y,sc=1):
    z=gz(x,y); R=empty(None,(x,y,z),(0,0,0),sc)
    tube([(0,0,-.1),(0,0,2.3)],.075,wood,R,res=5); br=F('br','#d9822b',.3,metal=.7)
    lathe([(.06,2.2),(.12,2.25),(.26,2.45),(.32,2.68),(.3,2.7),(.22,2.55)],br,R); 
    for a in range(3): tube([(math.cos(a*2.09)*.45,math.sin(a*2.09)*.45,-.05),(0,0,.8)],.04,wood,R,res=4)
    fires.append(('torch',(x,y,z+2.75*sc),sc)); point((x,y-.1,z+3.05*sc),95*P['fire'],'#ff8f35',.15)
def campfire(x,y,sc=1):
    z=gz(x,y); R=empty(None,(x,y,z),(0,0,0),sc); st=F('st','#7d7391',.9)
    for i in range(9): a=i*.698; ball((math.cos(a)*.55,math.sin(a)*.55,.05),(.17,.15,.13),st,R,seg=12,rings=8)
    for a in(.3,1.4,2.5): tube([(math.cos(a)*.45,math.sin(a)*.45,.08),(-math.cos(a)*.45,-math.sin(a)*.45,.2)],.07,wood,R,res=4)
    fires.append(('camp',(x,y,z+.1*sc),sc)); point((x,y,z+.7*sc),130*P['fire'],'#ff8f35',.2)
def boulder(x,y,r,c='#c07a55',seed=1):
    import bmesh; q=random.Random(seed); bm=bmesh.new()
    for i in range(22):
        d=Vector((q.gauss(0,1),q.gauss(0,1),q.gauss(0,1))).normalized(); bm.verts.new((d.x*r*1.25,d.y*r,d.z*r*.8))
    bmesh.ops.convex_hull(bm,input=bm.verts[:]); me=D.meshes.new('r'); bm.to_mesh(me); bm.free(); o=link(D.objects.new('r',me)); me.materials.append(F('bo',c,.9,bump=.6,bscale=5,col2='#8f4f44',nscale=1.5)); o.location=(x,y,gz(x,y)+r*.15); mod(o,'BEVEL',width=r*.09,segments=3,limit_method='NONE')
def pot(x,y,sc,c):
    z=gz(x,y); R=empty(None,(x,y,z),(0,0,0),sc); m=F('po',c,.55,bump=.1,bscale=8); m2=F('po2','#f3dcae',.6)
    lathe([(0,0),(.25,0),(.44,.25),(.48,.5),(.38,.78),(.24,.92),(.24,1.02),(.33,1.1),(.27,1.12),(.18,1.0)],m,R); tube([(math.cos(a)*.475,math.sin(a)*.475,.55) for a in [2*math.pi*i/24 for i in range(24)]],.03,m2,R,cyc=True)
def bush(x,y,sc,seed):
    q=random.Random(seed); z=gz(x,y); R=empty(None,(x,y,z),(0,0,0),sc); g=F('gb','#7fae4a',.7,col2='#5a8d45',nscale=2); v=[];f=[]
    for i in range(70):
        a=q.uniform(0,6.28); l=q.uniform(.5,1.05); e=q.uniform(.35,1.35); d=Vector((math.cos(a)*math.cos(e),math.sin(a)*math.cos(e),math.sin(e)))*l; w=Vector((-math.sin(a),math.cos(a),0))*.05; b=len(v); m=d*.5+Vector((0,0,.06)); v+=[(0,0,0),tuple(m-w),tuple(d),tuple(m+w)]; f.append((b,b+1,b+2,b+3))
    meshobj(v,f,g,R,False)
T=[(-4.0,8.2,1.15,.5,'#c9342f','#ffd27a'),(4.1,9.5,1.15,-.5,'#1b8f9e','#ffe9b8'),(-1.3,16.5,1.15,.12,'#6a3fa0','#ffc24f'),(-6.0,18,1.25,.4,'#ef8a24','#fff0c8'),(3.9,20,1.25,-.25,'#d23b52','#ffe0a0'),(7.6,24,1.25,-.4,'#1b8f9e','#ffe9b8'),
 (-3.6,27,1.3,.2,'#1b8f9e','#ffe9b8'),(1.3,30,1.3,0,'#ef8a24','#ffe6b0'),(6.0,35,1.4,-.2,'#6a3fa0','#ffc24f'),(-8.6,33,1.4,.3,'#c9342f','#ffd27a'),(-2.2,42,1.5,0,'#d23b52','#f2c877'),(3.4,46,1.5,0,'#1b8f9e','#ffe9b8'),(-7.5,48,1.5,.1,'#ef8a24','#ffe6b0'),(10,46,1.6,0,'#c9342f','#ffd27a'),(-13,46,1.5,0,'#6a3fa0','#ffc24f')]
for t in T: tent(*t)
palm(-4.75,11.5,1.35,.2); palm(-6.3,14,1.0,2.6); palm(5.6,13,1.3,2.8); palm(6.6,16,1.0,.4); palm(-9.5,28,1.4,1); palm(10.5,31,1.5,2)
torch(-2.75,1.8,1.0); torch(2.75,1.8,1.0); campfire(.9,10.5,1.15)
boulder(-2.35,-3.9,.42,seed=3); boulder(-1.95,-4.7,.2,seed=5); boulder(2.45,-3.4,.36,seed=8); boulder(2.9,.2,.3,seed=9); boulder(-3.1,.1,.3,seed=12)
pot(2.05,-4.3,.42,'#d9542c'); pot(3.3,4.6,.8,'#2398a0'); pot(2.75,4.0,.55,'#e0a24a'); pot(-3.35,4.3,.85,'#d9542c'); pot(-2.7,3.9,.55,'#e0a24a')
bush(-2.25,-2.9,.5,1); bush(1.95,-5.2,.38,2); bush(-2.95,1.2,.55,4); bush(3.2,2.4,.6,6)
r=P['sun']; sun(tuple(math.radians(a) for a in r),P['sp'],P['sc'],.03)
if mood=='night': area((0,58,26),(0,0,0),14,52000,'#ff8a35')
c=cam((0,-13.5,3.3),(0,0,4.35)); c.data.sensor_fit='VERTICAL'; c.data.angle=math.radians(50); c.data.clip_end=400
s.render.resolution_x=W; s.render.resolution_y=H
from bpy_extras.object_utils import world_to_camera_view as wc
C.view_layer.update()
pr=lambda p:[round(q,4) for q in ((wc(s,c,Vector(p)).x),1-wc(s,c,Vector(p)).y)]
json.dump(dict(fires=[(k,*pr(p),sc,round(pr(p)[1]-pr((p[0],p[1],p[2]+sc))[1],4)) for k,p,sc in fires],kid=pr((0,-3,0)),kidtop=pr((0,-3,2.4)),pillar=pr((0,60,0))),open('/tmp/art/out/scene.json','w'))
render(f'/tmp/art/out/land_{mood}.png',W,H)
