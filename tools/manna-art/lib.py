import sys; sys.path.insert(0,'/opt/bpylib')
import bpy, math, random, os
from mathutils import Vector, Matrix, Euler, noise
D=bpy.data; C=bpy.context
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene; s.render.engine='CYCLES'; s.cycles.device='CPU'
    s.cycles.samples=int(os.environ.get('SMP','48')); s.cycles.use_denoising=True; s.cycles.denoiser='OPENIMAGEDENOISE'
    s.cycles.max_bounces=5; s.cycles.use_adaptive_sampling=True
    s.render.film_transparent=True; s.view_settings.view_transform='Standard'; s.render.use_persistent_data=False
    s.render.image_settings.file_format='PNG'; s.render.image_settings.color_mode='RGBA'
    w=D.worlds.new('w'); s.world=w
    try: w.use_nodes=True
    except Exception: pass
    return s
def hexc(h):
    h=h.lstrip('#'); c=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple([x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4 for x in c]+[1])
def world(col,st=1):
    n=C.scene.world.node_tree.nodes.get('Background') or C.scene.world.node_tree.nodes.new('ShaderNodeBackground')
    n.inputs[0].default_value=hexc(col); n.inputs[1].default_value=st
def mat(name,col,rough=.55,sss=0,metal=0,emit=0,coat=0,bump=0,bscale=20,col2=None,nscale=4,sheen=0):
    m=D.materials.new(name)
    try: m.use_nodes=True
    except Exception: pass
    nt=m.node_tree; b=nt.nodes['Principled BSDF']; I=b.inputs
    I['Base Color'].default_value=hexc(col); I['Roughness'].default_value=rough; I['Metallic'].default_value=metal
    if sss: I['Subsurface Weight'].default_value=sss; I['Subsurface Radius'].default_value=(1,.4,.2); I['Subsurface Scale'].default_value=.08
    if emit: I['Emission Color'].default_value=hexc(col); I['Emission Strength'].default_value=emit
    if coat: I['Coat Weight'].default_value=coat; I['Coat Roughness'].default_value=.12
    if sheen: I['Sheen Weight'].default_value=sheen
    if col2:
        tc=nt.nodes.new('ShaderNodeTexCoord'); n=nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value=nscale; n.inputs['Detail'].default_value=5
        r=nt.nodes.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].position=.38; r.color_ramp.elements[1].position=.64
        r.color_ramp.elements[0].color=hexc(col); r.color_ramp.elements[1].color=hexc(col2)
        nt.links.new(tc.outputs['Object'],n.inputs['Vector']); nt.links.new(n.outputs[0],r.inputs[0]); nt.links.new(r.outputs[0],I['Base Color'])
    if bump:
        tc=nt.nodes.new('ShaderNodeTexCoord'); n=nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value=bscale; n.inputs['Detail'].default_value=6
        bp=nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value=bump; bp.inputs['Distance'].default_value=.05
        nt.links.new(tc.outputs['Object'],n.inputs['Vector']); nt.links.new(n.outputs[0],bp.inputs['Height']); nt.links.new(bp.outputs[0],I['Normal'])
    return m
def stripes(m,axis,stops):
    """hard colour bands along an object axis: stops=[(pos,hex)] in object units, remapped 0..1 over lo,hi"""
    nt=m.node_tree; b=nt.nodes['Principled BSDF']; lo=stops[0][0]; hi=stops[-1][0]+.001
    tc=nt.nodes.new('ShaderNodeTexCoord'); s=nt.nodes.new('ShaderNodeSeparateXYZ'); mr=nt.nodes.new('ShaderNodeMapRange')
    mr.inputs['From Min'].default_value=lo; mr.inputs['From Max'].default_value=hi
    r=nt.nodes.new('ShaderNodeValToRGB'); r.color_ramp.interpolation='CONSTANT'; e=r.color_ramp.elements
    while len(e)<len(stops): e.new(.5)
    for i,(p,c) in enumerate(stops): e[i].position=(p-lo)/(hi-lo)
    for i,(p,c) in enumerate(stops): e[i].color=hexc(c)
    nt.links.new(tc.outputs['Object'],s.inputs[0]); nt.links.new(s.outputs[axis],mr.inputs[0]); nt.links.new(mr.outputs[0],r.inputs[0]); nt.links.new(r.outputs[0],b.inputs['Base Color'])
def smooth(o):
    for p in o.data.polygons: p.use_smooth=True
def link(o,par=None):
    C.scene.collection.objects.link(o)
    if par: o.parent=par
    return o
def empty(par=None,loc=(0,0,0),rot=(0,0,0),s=1):
    o=link(D.objects.new('e',None),par); o.location=loc; o.rotation_euler=rot; o.scale=(s,s,s) if not hasattr(s,'__len__') else s; return o
def meshobj(v,f,m,par=None,sm=True,loc=(0,0,0)):
    me=D.meshes.new('m'); me.from_pydata(v,[],f); me.update(); o=link(D.objects.new('m',me),par); o.location=loc
    if m: me.materials.append(m)
    if sm: smooth(o)
    return o
def ball(loc,r,m,par=None,rot=(0,0,0),seg=40,rings=24):
    if not hasattr(r,'__len__'): r=(r,r,r)
    v=[];f=[]
    for i in range(rings+1):
        a=math.pi*i/rings
        for j in range(seg):
            b=2*math.pi*j/seg; v.append((math.sin(a)*math.cos(b),math.sin(a)*math.sin(b),math.cos(a)))
    for i in range(rings):
        for j in range(seg): f.append((i*seg+j,(i+1)*seg+j,(i+1)*seg+(j+1)%seg,i*seg+(j+1)%seg))
    o=meshobj(v,f,m,par,loc=loc); o.scale=r; o.rotation_euler=rot
    return o
def lathe(prof,m,par=None,loc=(0,0,0),seg=64,fold=0,nf=9,sx=1,sy=1,ph=0):
    v=[];f=[];n=len(prof); z0=prof[0][1]; z1=prof[-1][1]
    for r,z in prof:
        k=abs((z-z1)/((z0-z1) or 1))
        for j in range(seg):
            a=2*math.pi*j/seg; q=r*(1+fold*k*k*math.sin(a*nf+ph)); v.append((q*math.cos(a)*sx,q*math.sin(a)*sy,z))
    for i in range(n-1):
        for j in range(seg): f.append((i*seg+j,i*seg+(j+1)%seg,(i+1)*seg+(j+1)%seg,(i+1)*seg+j))
    return meshobj(v,f,m,par,loc=loc)
def tube(pts,rad,m,par=None,res=10,cyc=False):
    """smooth tube through points; rad number or list"""
    cu=D.curves.new('c','CURVE'); cu.dimensions='3D'; cu.bevel_depth=1; cu.bevel_resolution=res; cu.use_fill_caps=True; cu.resolution_u=12
    sp=cu.splines.new('NURBS'); sp.points.add(len(pts)-1); sp.order_u=min(4,len(pts)); sp.use_endpoint_u=not cyc; sp.use_cyclic_u=cyc
    for i,p in enumerate(pts):
        sp.points[i].co=(*p,1); sp.points[i].radius=rad[i] if hasattr(rad,'__len__') else rad
    o=link(D.objects.new('c',cu),par); cu.materials.append(m); return o
def mod(o,t,**k):
    x=o.modifiers.new(t,t)
    for a,b in k.items(): setattr(x,a,b)
    return x
def tex_disp(o,strength,scale,kind='CLOUDS',depth=3):
    t=D.textures.new('t',kind)
    t.noise_scale=scale
    if kind=='CLOUDS': t.noise_depth=depth
    return mod(o,'DISPLACE',texture=t,strength=strength,mid_level=.5)
def area(loc,tgt,size,power,col='#ffffff'):
    l=D.lights.new('a','AREA'); l.size=size; l.energy=power; l.color=hexc(col)[:3]
    o=link(D.objects.new('a',l)); o.location=loc; o.rotation_euler=(Vector(tgt)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); return o
def sun(rot,power,col='#ffffff',ang=.05):
    l=D.lights.new('s','SUN'); l.energy=power; l.color=hexc(col)[:3]; l.angle=ang
    o=link(D.objects.new('s',l)); o.rotation_euler=rot; return o
def point(loc,power,col,r=.1):
    l=D.lights.new('p','POINT'); l.energy=power; l.color=hexc(col)[:3]; l.shadow_soft_size=r
    o=link(D.objects.new('p',l)); o.location=loc; return o
def cam(loc,tgt,lens=50,ortho=None):
    c=D.cameras.new('c'); c.lens=lens
    if ortho: c.type='ORTHO'; c.ortho_scale=ortho
    o=link(D.objects.new('c',c)); o.location=loc; o.rotation_euler=(Vector(tgt)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); C.scene.camera=o; return o
def studio():
    """same key/fill/rim for every sprite, so they sit together"""
    world('#8fa0d8',.55)
    area((-3,-4,5),(0,0,1),3,430,'#fff0d8'); area((4,-3,1.5),(0,0,1),4,110,'#ffb0a0'); area((2.5,3.5,4),(0,0,1.2),2,520,'#ffc27a'); area((-3,3,2.5),(0,0,1.2),2,260,'#8fb4ff')
def render(path,w,h):
    s=C.scene; s.render.resolution_x=w; s.render.resolution_y=h; s.render.resolution_percentage=100; s.render.filepath=path; bpy.ops.render.render(write_still=True)
def clear(root):
    for o in list(root.children_recursive)+[root]: D.objects.remove(o,do_unlink=True)
