import sys,json,os,urllib.parse,urllib.request
sys.path.insert(0,'scripts')
import podcasts as P
K=os.environ['YOUTUBE_API_KEY'].strip()
def yt(path,**q):
    q['key']=K
    try: return json.load(urllib.request.urlopen('https://www.googleapis.com/youtube/v3/'+path+'?'+urllib.parse.urlencode(q),timeout=30))
    except Exception as e: return {'err':str(e)+(e.read()[:160].decode() if hasattr(e,'read') else '')}
H="""careynieuwhof CareyNieuwhofLeadership holypost theholypost HolyPostMedia PremierUnbelievable UnbelievableShow unbelievablejb AskNTWright bibleproject bibleprojectpodcast HolyCultureRadio holyculture trackstarz trackstarztv wadeoradio kinglegendtalks ChristianMusicGuys klove ccmmagazine newreleasetoday relevant relevantmagazine relevantpodcast UnashamedPodcast unashamed UnashamedwithPhilRobertson TheBibleRecap dgroupinternational albertmohler AlbertMohlerOfficial craiggroeschel craiggroeschelleadershippodcast justinbrierley maverickcitymusic lecrae TheDeepEndwithLecrae lecraeofficial CHHToday testimonyamusiciansstory worshipleadermag theworshipinitiative johnbevere churchleaders 95network lifechurchleadership leadershipcoachandystanley andystanley theologyintheraw prestonsprinkle whaddoyoumeme sadierobertson GirlsGoneBible WithThePerrys BryceCrawfordPodcast RuslanKD SeanMcDowell delafetestimonies jesuscalling tbn onedegreeofandy 1degreeofandy churchnewspod musicalmessengers danmcdonald TheBasementwithTimRoss basementwithtimross timrossofficial kirkfranklin SocialProofPodcast mercyculture seekermagazine worthyofthegospel thechosen DadvilleTV dadville bemarobot thebemapodcast""".split()
for h in H:
    r=yt('channels',part='snippet,statistics,contentDetails',forHandle='@'+h)
    i=(r.get('items') or [None])[0]
    if not i: print('NONE',h,r.get('err','')); continue
    s=i['statistics']; print('\nOK',h,i['id'],'|',i['snippet']['title'],'|',s.get('subscriberCount'),'subs',s.get('videoCount'),'vids |',i['snippet']['description'][:130].replace('\n',' '))
    p=yt('playlistItems',part='snippet',playlistId='UULF'+i['id'][2:],maxResults=4)
    for v in p.get('items',[]): print('    ',v['snippet']['publishedAt'][:10],v['snippet']['title'][:100])
print('\n=== PODCAST INDEX')
for t in ['The Briefing','The Briefing with Albert Mohler','The Basement Tim Ross','King Legend','Becoming Something','Testimony A Musician']:
    r=P.api('search/byterm',q=t,max=6)
    print('\n#',t)
    for f in r.get('feeds') or []: print('   ',f['id'],f.get('itunesId'),'|',f['title'][:60],'|',(f.get('author') or '')[:40],'|',f.get('url'),'| http',f.get('lastHttpStatus'),'dead',f.get('dead'),'new',f.get('newestItemPubdate') or f.get('newestItemPublishTime'),'eps',f.get('episodeCount'))
