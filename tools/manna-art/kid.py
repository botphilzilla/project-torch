from lib import *
V={'eli':dict(skin='#b9774a',hair='#2a1610',robe='#f3e2bf',st1='#1f8f9b',st2='#e2552f',sash='#d8432f',band='#1f8f9b'),
   'tirzah':dict(skin='#a96a42',hair='#23120e',robe='#c8385a',st1='#ffc24a',st2='#ffe6b0',sash='#ffb52e',band='#ffd9a0')}
V['eli2']=dict(V['eli'],robe='#fffaf0',st1='#ffb726',st2='#6a3fa0',sash='#6a3fa0',band='#ffb726'); V['tirzah2']=dict(V['tirzah'],robe='#fffaf0',st1='#ffb726',st2='#1f8f9b',sash='#1f8f9b',band='#fff0cf')
def mats(v):
    c=V[v]; M={}
    M['skin']=mat('skin',c['skin'],.5,sss=.25); M['hair']=mat('hair',c['hair'],.42,bump=.3,bscale=14)
    M['robe']=mat('robe',c['robe'],.85,bump=.25,bscale=60,sheen=.3); stripes(M['robe'],2,[(.3,c['st1']),(.37,c['robe']),(.42,c['st2']),(.46,c['robe']),(.51,c['st1']),(.54,c['robe']),(1.1,c['robe'])])
    M['slv']=mat('slv',c['robe'],.85,bump=.25,bscale=60,sheen=.3)
    M['trim']=mat('trim',c['st1'],.7); M['sash']=mat('sash',c['sash'],.7,bump=.2,bscale=40); M['band']=mat('band',c['band'],.75,bump=.2,bscale=40)
    M['eye']=mat('eye','#1b0d0a',.08,coat=1); M['hi']=mat('hi','#ffffff',.3,emit=1.2); M['white']=mat('w','#fffaf2',.25,coat=.5)
    M['mouth']=mat('mouth','#6d1518',.5); M['tongue']=mat('tongue','#f0716a',.4); M['sandal']=mat('sandal','#6b3a1c',.6); M['gold']=mat('gold','#ffc23d',.25,metal=1)
    # blush on the cheeks
    nt=M['skin'].node_tree; b=nt.nodes['Principled BSDF']; tc=nt.nodes.new('ShaderNodeTexCoord'); prev=None
    for sx in (-1,1):
        d=nt.nodes.new('ShaderNodeVectorMath'); d.operation='DISTANCE'; d.inputs[1].default_value=(sx*.6,-.74,-.3)
        nt.links.new(tc.outputs['Object'],d.inputs[0]); mr=nt.nodes.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value=.1; mr.inputs['From Max'].default_value=.36; mr.inputs['To Min'].default_value=.55; mr.inputs['To Max'].default_value=0
        nt.links.new(d.outputs['Value'],mr.inputs[0]); mx=nt.nodes.new('ShaderNodeMix'); mx.data_type='RGBA'
        nt.links.new(mr.outputs[0],mx.inputs[0]); 
        A=[i for i in mx.inputs if i.type=='RGBA']; A[1].default_value=hexc('#f0563f')
        if prev: nt.links.new(prev,A[0])
        else: A[0].default_value=hexc(c['skin'])
        prev=[o for o in mx.outputs if o.type=='RGBA'][0]
    M['face']=M['skin'].copy(); nt=M['skin'].node_tree
    f=M['face'].node_tree; mxs=[n for n in f.nodes if n.bl_idname=='ShaderNodeMix']; last=[n for n in mxs if not any(l.from_node==n for l in f.links)][0]
    f.links.new([o for o in last.outputs if o.type=='RGBA'][0],f.nodes['Principled BSDF'].inputs['Base Color'])
    return M
def leg(R,M,sx,foot,lift):
    hip=Vector((sx*.15,0,.52)); ft=Vector((sx*.15,foot,.1+lift)); mid=(hip+ft)/2+Vector((0,-.09-lift*.35,.04))
    tube([hip,mid,ft],[.1,.095,.08],M['skin'],R)
    tilt=-lift*2.2 if foot>0 else lift*.8
    e=empty(R,ft,(tilt,0,0)); ball((0,-.07,-.03),(.105,.17,.075),M['skin'],e); ball((0,-.07,-.085),(.115,.185,.03),M['sandal'],e); tube([(-.1,-.1,-.05),(-.05,-.12,.045),(.05,-.12,.045),(.1,-.1,-.05)],.018,M['sandal'],e); tube([(-.08,.03,-.03),(0,.0,.06),(.08,.03,-.03)],.018,M['sandal'],e)
def kid(v,M,mode='idle',t=0,yaw=0):
    """returns root and the height where the basket sits"""
    R=empty(rot=(0,0,yaw)); a=2*math.pi*t
    if mode=='run': bob=.075*abs(math.sin(a)); lean=.16; f1=math.sin(a)*.34; f2=-f1; l1=max(0,math.cos(a))*.26; l2=max(0,-math.cos(a))*.26
    elif mode=='hit': bob=0; lean=-.12; f1=-.16;f2=.14;l1=l2=0
    elif mode=='cheer': bob=.22*math.sin(math.pi*t)**1; lean=-.04; f1=f2=0; l1=l2=0
    else: bob=.018*math.sin(a); lean=0; f1=f2=0;l1=l2=0
    lz=bob if mode=='cheer' else 0
    leg(R,M,-1,f1,l1+lz); leg(R,M,1,f2,l2+lz)
    B=empty(R,(0,0,bob),(lean,0,0)); sway=math.sin(a)*.1 if mode=='run' else 0
    o=lathe([(.43,.32),(.435,.34),(.41,.42),(.37,.56),(.325,.7),(.285,.84),(.24,.95),(.15,1.02)],M['robe'],B,fold=.05,nf=9,sy=.88,ph=a if mode=='run' else 0); mod(o,'SOLIDIFY',thickness=.03)
    lathe([(.34,.63),(.362,.655),(.362,.72),(.335,.745)],M['sash'],B,sy=.9); tube([(.2,-.3,.7),(.25,-.36,.6),(.24+sway*.3,-.37,.48+abs(sway)*.2)],[.045,.05,.055],M['sash'],B); ball((.2,-.31,.69),(.06,.05,.06),M['sash'],B)
    H=empty(B,(0,0,1.42),(.0 if mode!='hit' else -.1,.12*math.sin(a) if mode=='idle' else 0,0))
    ball((0,0,0),(.5,.46,.46),M['face'],H,seg=64,rings=40)
    for s in(-1,1): ball((s*.485,.03,-.05),(.07,.09,.11),M['skin'],H)
    # face
    fy=lambda x,z:-.46*math.sqrt(max(0,1-(x/.5)**2-(z/.46)**2))
    for s in(-1,1):
        x,z=s*.175,-.03; y=fy(x,z)
        if mode in('cheer',): tube([(x-.085,y-.02,z-.03),(x-.04,y-.035,z+.075),(x+.04,y-.035,z+.075),(x+.085,y-.02,z-.03)],.024,M['eye'],H)
        elif mode=='hit':
            tube([(x-s*.07,y-.03,z+.06),(x+s*.05,y-.04,z),(x-s*.07,y-.03,z-.06)],.024,M['eye'],H)
        else:
            blink=mode=='idle' and abs(t-.75)<.06
            ball((x,y+.005,z),(.083,.045,.018 if blink else .118),M['eye'],H,rot=(0,0,s*.35))
            if not blink: ball((x-.022,y-.042,z+.048),(.03,.016,.034),M['hi'],H); ball((x+.03,y-.04,z-.045),(.014,.01,.016),M['hi'],H)
        bz=z+.19+(.03 if mode!='hit' else -.02); tube([(x-s*.075,fy(x-s*.075,bz)-.012,bz-(.0 if mode!='hit' else .04)),(x,fy(x,bz)-.02,bz+.028),(x+s*.085,fy(x+s*.085,bz-.02)-.012,bz-.015)],[.017,.024,.014],M['hair'],H)
    ball((0,fy(0,-.1)-.012,-.105),(.042,.04,.034),M['skin'],H)
    mz=-.2
    if mode=='hit': ball((0,fy(0,mz)+.0,mz-.02),(.045,.03,.05),M['mouth'],H)
    else:
        w=.115 if mode!='cheer' else .135; d=.1 if mode!='cheer' else .13
        vs=[(0,-.018,0)];n=22
        pts=[(w*math.cos(math.pi+math.pi*i/n),d*math.sin(math.pi+math.pi*i/n)) for i in range(n+1)]
        vs=[(px,fy(px,mz+pz)-.007,mz+pz) for px,pz in pts]+[(0,fy(0,mz)-.007,mz)]
        meshobj(vs,[(i,i+1,n+1) for i in range(n)],M['mouth'],H)
        ball((0,fy(0,mz-d*.7)+.004,mz-d*.68),(w*.5,.014,d*.26),M['tongue'],H)
        tube([(-w*.75,fy(w*.75,mz)-.008,mz-.008),(0,fy(0,mz)-.014,mz-.012),(w*.75,fy(w*.75,mz)-.008,mz-.008)],.014,M['white'],H)
    # hair
    rnd=random.Random(5)
    if v.startswith('eli'):
        cap=ball((0,.045,.05),(.52,.475,.47),M['hair'],H,seg=48,rings=30)
        me=cap.data; import bmesh; bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.delete(bm,geom=[p for p in bm.verts if p.co.y<-.35 and p.co.z<.5 or p.co.z<-.45 or (p.co.y<.1 and p.co.z<-.1)],context='VERTS'); bm.to_mesh(me); bm.free()
        for i in range(95):
            th=rnd.uniform(0,6.283); ph=rnd.uniform(.25,1.85); d=Vector((math.sin(ph)*math.cos(th),math.sin(ph)*math.sin(th),math.cos(ph)))
            if d.y<-.3 and d.z<.55: continue
            if d.y<.15 and d.z<.0: continue
            ball((d.x*.52,d.y*.48+.03,d.z*.47+.03),rnd.uniform(.075,.115),M['hair'],H,seg=16,rings=10)
        for i in range(8):
            x=-.33+i*.094; ball((x,fy(x,.3)-.02+rnd.uniform(-.01,.02),.315+rnd.uniform(-.02,.02)),rnd.uniform(.07,.09),M['hair'],H,seg=16,rings=10)
    else:
        for s in(-1,1): 
            tube([(0,fy(0,.36)-.0,.38),(s*.24,fy(.24,.3)-.03,.27),(s*.44,-.2,.0),(s*.47,-.1,-.25)],[.05,.09,.085,.05],M['hair'],H)
            tube([(s*.42,-.12,-.22),(s*.47+sway*.3,-.2,-.42),(s*.42+sway*.4,-.24,-.62)],[.07,.075,.045],M['hair'],H); ball((s*.42+sway*.38,-.24,-.58),(.05,.05,.035),M['gold'],H)
        import bmesh
        o=ball((0,.05,.02),(.565,.515,.51),M['band'],H,seg=72,rings=48); bm=bmesh.new(); bm.from_mesh(o.data)
        nn=Vector((0,.80,.60)); dd=-.02
        bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],plane_co=nn*dd,plane_no=nn,clear_inner=True); bm.to_mesh(o.data); bm.free(); smooth(o); mod(o,'SOLIDIFY',thickness=.06)
        u=Vector((1,0,0)); w=nn.cross(u); c0=nn*dd; q=math.sqrt(1-dd*dd)
        tube([(0+(c0+u*math.cos(b)*q+w*math.sin(b)*q).x*.57,.05+(c0+u*math.cos(b)*q+w*math.sin(b)*q).y*.52,.02+(c0+u*math.cos(b)*q+w*math.sin(b)*q).z*.515) for b in [2*math.pi*i/32 for i in range(32)]],.036,M['sash'],H,cyc=True)
        vk=ball((sway*.6,.36+abs(sway)*.5,-.5),(.4,.15,.46),M['band'],H,rot=(.18+abs(sway)*1.5,0,0)); mod(vk,'SMOOTH',factor=.5)
    if v.startswith('eli'):
        p=[(math.cos(b)*.545,math.sin(b)*.5+.03,.285-.07*math.sin(b)) for b in [2*math.pi*i/24 for i in range(24)]]; tube(p,.04,M['band'],H,cyc=True)
        tube([(.45,.32,.2),(.55+sway,.45,.1),(.56+sway*2,.5,-.08)],[.04,.05,.03],M['band'],H)
    # arms up to the basket
    top=1.42+.5
    for s in(-1,1):
        if mode=='hit': sh=(s*.25,-.02,.9); el=(s*.56,-.05,1.12); hd=(s*.6,-.1,1.78)
        else: sh=(s*.25,-.02,.9); el=(s*.66,-.06,1.1); hd=(s*.57,-.12,1.84)
        el=Vector(el);hd=Vector(hd);sh=Vector(sh)
        tube([sh,sh.lerp(el,.6),el,el.lerp(hd,.6),hd],[.09,.085,.08,.075,.065],M['skin'],B)
        o=tube([sh,sh.lerp(el,.45),el*.97+sh*.03],[.13,.13,.15],M['slv'],B); tube([(el*.93+sh*.07),(el*.99+sh*.01)],.157,M['trim'],B); ball(sh+Vector((-s*.03,0,-.01)),(.15,.15,.16),M['slv'],B)
        ball(hd+Vector((-s*.0,-.02,.05)),(.095,.1,.105),M['skin'],B); ball(hd+Vector((-s*.075,-.05,.05)),(.04,.045,.05),M['skin'],B)
    zz=(math.cos(lean)*top+bob); return R,zz
BK={0:('#e0a04e','#b8702a','#8a4a1b','#f0b964','#c47d33'),1:('#22a6ad','#14808e','#0d5560','#ffe2a6','#f0b964'),2:('#8a4fd0','#6330a8','#3d1a70','#ffc23d','#e8921c'),3:('#ffc531','#f39a14','#a85a08','#fff0b0','#ffc531')}
def basket(fill,par=None,style=0):
    q1,q2,q3,q4,q5=BK[style]; g=style==3
    R=empty(par); W1=mat('w1',q1,.25 if g else .6,bump=.2,bscale=40,col2=q2,nscale=9,metal=.35 if g else 0,coat=.7 if g else 0); W2=mat('w2',q3,.7); rim=mat('rim',q4,.25 if g else .5,col2=q5,nscale=12,coat=.6 if g else 0); BR=mat('br','#fff3d6',.5,sss=.4,col2='#f7d79a',nscale=6)
    n=26; rows=9
    rad=lambda k:.43+.2*k**.8
    lathe([(.4,0),(.43,.02)]+[(rad(k/8)-.03,.44*k/8) for k in range(9)],W2,R)
    for r in range(rows):
        z=.03+r*.047; k=z/.44; p=[]
        for i in range(n*2):
            a=2*math.pi*i/(n*2); p.append((math.cos(a)*(rad(k)+(.018 if (i//1+r)%2 else -.012)),math.sin(a)*(rad(k)+(.018 if (i+r)%2 else -.012)),z))
        tube(p,.027,W1,R,res=5,cyc=True)
    for q in range(2):
        p=[(math.cos(a)*(.635+.014*math.cos(a*14+q*math.pi)),math.sin(a)*(.635+.014*math.cos(a*14+q*math.pi)),.455+.022*math.sin(a*14+q*math.pi)) for a in [2*math.pi*i/168 for i in range(168)]]; tube(p,.036,rim,R,res=6,cyc=True)
    rnd=random.Random(3)
    if fill:
        ball((0,0,.36),(.56,.56,[0,.08,.16,.24,.32][fill]),BR,R)
        for i in range([0,16,24,32,40][fill]):
            a=rnd.uniform(0,6.28); q=math.sqrt(rnd.random())*.5; h=[0,.08,.16,.24,.32][fill]*math.sqrt(max(0,1-(q/.56)**2)); ball((math.cos(a)*q,math.sin(a)*q,.37+h),(.12,.11,.075),BR,R,rot=(rnd.uniform(-.5,.5),rnd.uniform(-.5,.5),0),seg=20,rings=12)
    return R
