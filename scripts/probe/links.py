import json,urllib.request,urllib.error,concurrent.futures as cf,collections
UA={'User-Agent':'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36'}
class R(urllib.request.HTTPRedirectHandler):
    def __init__(s): s.h=[]
    def redirect_request(s,q,f,c,m,h,n): s.h.append(n); return super().redirect_request(q,f,c,m,h,n)
def go(u,rng):
    r=R(); o=urllib.request.build_opener(r); h=dict(UA)
    if rng: h['Range']='bytes=0-2047'
    try:
        x=o.open(urllib.request.Request(u,headers=h),timeout=20); b=x.read(2048)
        return x.status,x.headers.get('Content-Type'),x.headers.get('Accept-Ranges') or x.headers.get('Content-Range'),any(z.startswith('http:') for z in [u]+r.h),x.url,len(b)
    except urllib.error.HTTPError as e: return e.code,'','',any(z.startswith('http:') for z in [u]+r.h),e.url,0
    except Exception as e: return 0,repr(e)[:90],'',False,u,0
A=json.load(open('site/pod/audio.json'))['shows']; P=json.load(open('site/podcasts.json'))['l']
J=[('ep',s['k'],x[0][:50],x[3]) for s in A for x in s['eps']]+[('link',s['k'],k,s[k]) for s in A for k in('ap','pi') if s.get(k)]+[('chart',x['t'][:40],k,x[k]) for x in P[:60] for k in('ap','pi') if x.get(k)]
n=collections.Counter()
with cf.ThreadPoolExecutor(12) as t:
    for j,r in zip(J,t.map(lambda j:go(j[3],j[0]=='ep'),J)):
        ok=r[0] in(200,206) and (j[0]!='ep' or 'audio' in(r[1] or '') or 'octet' in (r[1] or ''))
        n[j[0],r[0],(r[1] or '')[:22],'http-hop' if r[3] else '']+=1
        if not ok or (j[0]=='ep' and r[3]): print('BAD' if not ok else 'HTTP',*j,r,flush=True)
print('no episodes:',[s['k'] for s in A if not s['eps']])
for k,v in n.most_common(): print(v,k)
