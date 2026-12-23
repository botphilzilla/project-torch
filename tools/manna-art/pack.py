from PIL import Image
import json,glob,re,os
O='/home/user/project-torch/site/games/manna/'; A={}
def grid(names,w,h,cols):
    n=len(names); im=Image.new('RGBA',(cols*w,-(-n//cols)*h))
    for i,f in enumerate(names): im.paste(Image.open(f),((i%cols)*w,(i//cols)*h))
    return im
for k in('eli','tirzah','eli2','tirzah2'):
    f=sorted(glob.glob(f'out/f/{k}_*.png')); im=grid(f,256,304,6); im.save(O+k+'.webp',quality=86,alpha_quality=90,method=6); A[k]=dict(f=k+'.webp',x=0,y=0,w=256,h=304,c=6,n=len(f),W=im.width)
rows=[('manna',112,112,14),('rocka',112,112,14),('rockb',112,112,14),('quail',144,144,8),('jar',160,160,8),('basket',200,150,5),('heart',96,96,2),('star',200,200,1),('staroff',200,200,1),('cloud',384,192,3)]
W=1568; y=0; x=0; rh=0; P=[]
for n,w,h,c in rows:
    im=grid(sorted(glob.glob(f'out/f/{n}_*.png')),w,h,c)
    if x+im.width>W: x=0; y+=rh; rh=0
    P.append((n,im,x,y,w,h,c)); x+=im.width; rh=max(rh,im.height)
S=Image.new('RGBA',(W,y+rh))
for n,im,x,y,w,h,c in P: S.paste(im,(x,y)); A[n]=dict(f='items.webp',x=x,y=y,w=w,h=h,c=c,n=len(glob.glob(f'out/f/{n}_*.png')),W=W)
S.save(O+'items.webp',quality=88,alpha_quality=92,method=6)
ex=[(f'bk{i}',200,150,5) for i in(1,2,3)]+[('lamb',144,144,7),('medal',176,176,3),('robeicon',150,150,1)]
a=Image.open('out/f/eli2_18.png').crop((8,20,248,260)).resize((150,150),Image.LANCZOS); a.save('out/f/robeicon_00.png')
P=[];x=y=rh=0;W=1008
for n,w,h,c in ex:
    im=grid(sorted(glob.glob(f'out/f/{n}_*.png')),w,h,c)
    if x+im.width>W: x=0; y+=rh; rh=0
    P.append((n,im,x,y,w,h,c)); x+=im.width; rh=max(rh,im.height)
S=Image.new('RGBA',(W,y+rh))
for n,im,x,y,w,h,c in P: S.paste(im,(x,y)); A[n]=dict(f='extra.webp',x=x,y=y,w=w,h=h,c=c,n=len(glob.glob(f'out/f/{n}_*.png')),W=W)
S.save(O+'extra.webp',quality=86,alpha_quality=90,method=6)
l=Image.open('out/logo.png'); l=l.crop(l.getbbox()); l.save(O+'logo.webp',quality=90,method=6); print('logo',l.size)
for m in('dawn','day','dusk','night'): Image.open(f'out/land_{m}.png').save(O+f'land-{m}.webp',quality=84,alpha_quality=90,method=6)
sc=json.load(open('out/scene.json')); L=dict(fires=sc['fires'],kid={k:json.load(open(f'out/{k}.json')) for k in('eli','tirzah')})
s=open(O+'manna.js').read(); j=lambda o:json.dumps(o,separators=(',',':'))
s=re.sub(r'/\*ATLAS\*/.*?/\*END\*/',lambda _:'/*ATLAS*/'+j(A)+'/*END*/',s,flags=re.S); s=re.sub(r'/\*LAND\*/.*?/\*END\*/',lambda _:'/*LAND*/'+j(L)+'/*END*/',s,flags=re.S); open(O+'manna.js','w').write(s)
for f in sorted(os.listdir(O)): print(f,os.path.getsize(O+f)//1024,'KB')
