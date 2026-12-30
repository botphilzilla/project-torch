import csv,json,re,sys
from concurrent.futures import ThreadPoolExecutor as T
sys.path.insert(0,'scripts')
import ytapi
c=ytapi.Client(450)
R=list(csv.DictReader(open('chk.csv')))
def res(r):
    u=r['youtube'].split('youtube.com/')[1].strip('/')
    if r['channel_id']: q=[('id',r['channel_id'])]
    elif u.startswith('channel/'): q=[('id',u[8:])]
    elif u.startswith('user/'): q=[('forUsername',u[5:]),('forHandle','@'+u[5:])]
    else:
        h=re.sub(r'^(c/|@)','',u); q=[('forHandle','@'+h)]+([] if u.startswith('@') else [('forUsername',h)])
    for k,v in q:
        j=c.call('channels',part='snippet,statistics',**{k:v})
        if j is None: return {'key':r['key'],'err':'unanswered'}
        if j.get('items'):
            i=j['items'][0];s=i['snippet']
            o={'key':r['key'],'via':k,'cid':i['id'],'title':s['title'],'url':s.get('customUrl'),'desc':s.get('description','')[:160],'subs':i['statistics'].get('subscriberCount'),'videos':i['statistics'].get('videoCount')}
            v=c.uploads(i['id'],n=25); o['v']=v
            return o
    return {'key':r['key'],'err':'no channel'}
with T(8) as p: O=list(p.map(res,R))
ids=[v for o in O for v in (o.get('v') or [])]; V={}
for n in range(0,len(ids),50):
    j=c.call('videos',part='snippet,liveStreamingDetails',id=','.join(ids[n:n+50]))
    for i in (j or {}).get('items',[]): V[i['id']]=i
for o in O:
    vs=o.pop('v',None); o['listed']=None if vs is None else len(vs)
    o['vids']=[[V[x]['snippet']['publishedAt'][:10],(V[x].get('liveStreamingDetails') or {}).get('actualStartTime','')[:16],V[x]['snippet']['title'][:70]] for x in (vs or []) if x in V]
    print('ROW '+json.dumps(o,ensure_ascii=False))
print('UNITS',c.used,'dead',c.dead)
