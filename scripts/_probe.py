import sys,json,os,urllib.parse,urllib.request
sys.path.insert(0,'scripts')
import podcasts as P
K=os.environ['YOUTUBE_API_KEY'].strip()
def yt(path,**q):
    q['key']=K
    try: return json.load(urllib.request.urlopen('https://www.googleapis.com/youtube/v3/'+path+'?'+urllib.parse.urlencode(q),timeout=30))
    except Exception as e: return {'err':str(e)+(e.read()[:160].decode() if hasattr(e,'read') else '')}
H="""JoshMondayMusic joshmondaymusicandpodcast joshmonday JoshMondayMusicandPodcast purefrequency purefrequencypodcast christiangeeksrockcast christiangeeks ChristianGeeksRockcast southsiderabbi SouthsideRabbi cooperstuff cooperstuffpodcast johnlcooper matthewwest theMatthewWest andymineo dee1music travisgreene intentionalpodcast goldcity blackflamewithgaisebaba gaisebaba blackflamepodcast theafrogospelpodcast afrogospelpodcast marcoswitt marcoswittpodcast danilomontero alexcampos redimi2oficial redimi2 evancraft christinedclario funkymusic kingsdream kingsdreament hollaticspodcast bizzle godovermoney derekminor thebookkeeper247 tbk247 mattredman bethelmusic seanfeucht jeremycamp davidcrowder drewandellieholcomb ellieholcomb jacklynmcreynolds jonathanmcreynolds jekalyncarr ericacampbell getupmornin worshiponline worshiptogether brianheadwelch rockonpurpose rocknmetalfaith maverickcity nakedpastor danteb tyetribbett deitrickhaddon laceysturm tobymac dadvillepodcast amygrant jessray majoydan""".split()
for h in H:
    r=yt('channels',part='snippet,statistics,contentDetails',forHandle='@'+h)
    i=(r.get('items') or [None])[0]
    if not i: print('NONE',h,r.get('err','')); continue
    s=i['statistics']; print('\nOK',h,i['id'],'|',i['snippet']['title'],'|',s.get('subscriberCount'),'subs',s.get('videoCount'),'vids |',i['snippet']['description'][:130].replace('\n',' '))
    p=yt('playlistItems',part='snippet',playlistId='UULF'+i['id'][2:],maxResults=4)
    for v in p.get('items',[]): print('    ',v['snippet']['publishedAt'][:10],v['snippet']['title'][:100])
print('\n=== PODCAST INDEX')
for t in ['Pure Frequency','Christian Geeks Rockcast','Josh Monday','Southside Rabbi','Cooper Stuff','Matthew West Podcast','BLACK FLAME Gaise Baba','The Afrogospel Podcast','Marcos Witt','Lecrae The Deep End','Trackstarz','The Briefing with Albert Mohler Albert Mohler','Andy Mineo','Kings Dream','Double Take Gold City','Jess Ray','Dadville','Redimi2','Limoblaze','Derek Minor','Propaganda Hood Politics','Travis Greene Intentional','1 Degree of Andy','Rock N Metal Faith']:
    r=P.api('search/byterm',q=t,max=6)
    print('\n#',t)
    for f in r.get('feeds') or []: print('   ',f['id'],f.get('itunesId'),'|',f['title'][:60],'|',(f.get('author') or '')[:40],'|',f.get('url'),'| http',f.get('lastHttpStatus'),'dead',f.get('dead'),'new',f.get('newestItemPubdate') or f.get('newestItemPublishTime'),'eps',f.get('episodeCount'))

print('\n=== SEARCH')
for q,l in [('Christian hip hop artist podcast hosted by rapper','en'),('podcast cantante cristiano entrevista adoración','es'),('gospel artist podcast Nigeria afrogospel conversation','en')]:
    r=yt('search',part='snippet',q=q,type='channel',maxResults=25,relevanceLanguage=l); ids=[i['id']['channelId'] for i in r.get('items',[])]
    print('\n#',q,r.get('err',''))
    if ids:
        for i in yt('channels',part='snippet,statistics',id=','.join(ids),maxResults=50).get('items',[]): print('  ',i['id'],i['snippet'].get('customUrl'),'|',i['snippet']['title'],'|',i['statistics'].get('subscriberCount'),i['statistics'].get('videoCount'),'|',i['snippet']['description'][:110].replace('\n',' '))
