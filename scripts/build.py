"""Build the charts and artist pages from the weekly snapshots.

With two snapshots at least 5 days apart, songs and artists are ranked by views gained
since the previous snapshot. With only one, songs are ranked by views per day since upload.
Keeps chart history in data/history.json and writes site/data.json plus site/artists/<key>.json.
"""
import csv, gzip, json, re, shutil, unicodedata
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOP = 100
DEEP = 1000  # the TORCH 1000: how far down every chart is ranked (members see past #100)
NON = re.compile(r"#shorts|#short\b|podcast|interview|live ?stream|livestream|vlog|reaction|episode|epis[oó]dio|\bep\.? ?\d|sermon|q ?& ?a|unboxing|behind the scenes|teaser|trailer|snippet|preview|announcement|giveaway|tutorial|breakdown|first time hearing|react|addresses|allegation|drama|explained|review|news|debate|pov:|#fanvideo|throwback|racing|stream|24/7|live show|🔴|my few cents|no ads|no ai|\(but |w/ |pr[eê]mio|award show|interview|entrevista|podcast|sermon|vlog|type beat|reaction", re.I)
# DJ mixes, sets, hour-long playlists and full albums are not single songs, so they never chart (Philip, Dec 18).
MIXES = re.compile(r"\bdj (?:mix|set)\b|\b(?:full|live|dj|festival|minute|min) set\b|\[full set\]|\bmix ?set\b|\bmegamix\b|\bminimix\b|\bcontinuous mix\b|\bnon-?stop\b|\bmix (?:vol|volume|#|no\.?|pt|part|series|20\d\d)\b|\b(?:\d+(?:\.\d+)?|one|two|three) ?hours?\b|(?<!:)\b(?:[2-9]\d|1\d\d) ?min(?:ute)?s?\b|\b(?:christian|gospel|worship|edm|praise|party|workout|gym|summer|best|club|dance|deep|progressive|melodic|tech|euphoric|playlist|beat)(?: \w+)? (?:house |edm |dance |club )?mix\b|\bmix\s*#?\d|\bfull album\b|\bcompilation\b|\bboiler room\b|\bradio show\b|\bguest mix\b|\bbeat tape\b", re.I)
# Talk videos on artists' channels (Philip, Dec 20): interviews, podcast episodes and conversations. Never songs;
# they get their own "Talks & podcasts" section on the profile and chart on the Creators page.
TALK = re.compile(r"\bintroduces? ['\"‘“]|\bconvo\b|\ba conversation (?:with|about)\b|\bhave a [\w ]*conversation\b|\bsits? down with\b|\bsat down with\b|\bi asked\b|\bexposes?\b|\btalks? (?:about|with) [A-Z]|\bopens up\b|\bgets vulnerable\b|\bthe story (?:he|she|they) never\b|\bstory behind\b|\bbehind the song\b|^[A-Z][\w.'’ -]{2,40}: (?:why|what|how|who|when|where|is|are|can|does|did|should)\b|\bwhy i became\b|podcast|interview|entrevista|\bepisode\b|epis[oó]dio|\bq ?& ?a\b|sermon|bible study|\bdiscussion with\b|\bS\d\dE\d\d\b")
# Lyric videos (Philip, Dec 21): Lyric/Lyrics, Typography, Letra/Letras, Paroles, Songtext, Liedtext, Testo, Lirik, Lírica, 가사, 歌詞, sing-along, "with words".
LYRIC = re.compile(r"\blyric|\blyrics\b|typograph|\bletras?\b|\bparoles\b|songtext|liedtext|\btesto\b|\blirik\b|\bl[ií]rica\b|가사|歌詞|歌词|\bsing[ -]?along\b|\bwith words\b", re.I)
NOLYR = re.compile(r"karaoke|instrumental|\bminus one\b|backing track|\breact(?:s|ion|ing)?\b|que letra", re.I)
SONGY = re.compile(r"lyric|official (?:music )?video|\(audio\)|visuali[sz]er|freestyle|remix|cover\b|\(live", re.I)
MUS = re.compile(r"official|video|lyric|audio|visuali[sz]er|ft\.|feat|prod\.|remix|freestyle| - | – |\| ", re.I)
SUBS = {
    "Praise & Worship": ["Church Worship", "Independent / Folk"],
    "CCM / Pop": ["Pop", "Indie / Alt CCM", "Inspirational / AC", "Kids & Family", "Christian K-pop"],
    "Gospel": ["Contemporary", "Traditional", "Gospel Worship", "Choir"],
    "Rock & Metal": ["Rock", "Alternative", "Punk", "Metal / Hardcore"],
    "Afrogospel": ["Nigerian", "Ghanaian", "South African", "East African", "Central African"],
    "Latin": ["Adoración (Spanish Worship)", "Pop Cristiano", "Urbano Cristiano", "Brazilian Gospel"],
    "Caribbean": ["Gospel Soca", "Gospel Reggae", "Gospel Dancehall", "Haitian Gospel"],
    "Country & Roots": ["Christian Country", "Southern Gospel", "Bluegrass", "Folk / Americana"],
    "Electronic & Dance": ["Progressive House / Big Room", "Melodic / Deep / Organic House", "Trance", "Future Bass / Melodic Dubstep", "Dance-Pop / Pop EDM", "Chillout / Ambient Worship"],
}
GENRES = ["All", "Hip-Hop", "Praise & Worship", "CCM / Pop", "Gospel", "Rock & Metal", "Afrogospel", "Latin", "Country & Roots", "R&B / Soul", "Caribbean", "Electronic & Dance", "Christmas"]
# Christmas songs get their own chart and stay out of the regular genre charts. They count on the
# all-genre Hot 100 only in the Christmas season (Nov 15 to Jan 6).
# A song that is clearly EDM (house mix, dubstep, trance...) charts in Electronic & Dance whatever
# the artist's main genre, so a hip-hop artist's EDM single lands where it belongs.
EDM = re.compile(r"\bedm\b|(?:deep|tech|progressive|future|bass|melodic) house|house (?:re)?mix|dubstep|\btrance\b|techno|drum ?(?:&|and|n'?) ?bass|\bdnb\b|future bass|club mix|\brave\b|hardstyle|dance remix", re.I)


def xmas_season(day):
    return (day.month == 11 and day.day >= 15) or day.month == 12 or (day.month == 1 and day.day <= 6)
XMAS = re.compile(r"christmas|xmas|navidad|\bnatal\b|no[eë]l\b|silent night|holy night|joy to the world|hark the herald|away in a manger|come,? all ye faithful|o come,? o come|little drummer boy|mary,? did you know|go tell it on the mountain|jingle|winter wonderland|angels we have heard|we three kings|santa claus|\badvent\b|noche de paz|noite feliz|little town of bethlehem|what child is this|god rest ye|weihnacht", re.I)


def d(s):
    return date.fromisoformat(s[:10])


US_WORDS = {"akron","altoona","american samoa","anaheim","ashe county","austin","baltimore","bay city","bedford","bedford county","boston","corona","corvallis","daniels","deland","des moines","dixon","durham","eufaula","fort worth","franklin","georgia","grand rapids","homestead","huntington beach","jersey city","kansas city","lawrence","lexington","lubbock","maine","maryland","miami","missouri","montclair","new york city","north carolina","north las vegas","northumberland county","oklahoma","orangevale","orlando","oxnard","pennsylvania","philadelphia","pigeon forge","pinehurst","porterville","portland","sacramento","salt lake city","san antonio","santa barbara","searcy","seattle","springfield","st. louis","tampa","tennessee","the bronx","tulsa","vineland","wausau","west palm beach","winston-salem","lancaster county","usa", "us", "united states", "united states of america", "nashville", "atlanta", "detroit", "pensacola", "dallas", "ohio", "greensboro", "chattanooga", "cleveland", "wilmington", "poteau", "houston", "oregon", "boulder", "mobile", "el paso", "grapevine", "pittsburgh", "starkville", "lancaster", "weatherford", "los angeles", "chicago", "memphis", "texas", "california", "florida", "new york"}
FIX = {"trinidad \\u0026 tobago": "Trinidad and Tobago","trinidad & tobago": "Trinidad and Tobago","england": "United Kingdom","wales": "United Kingdom","london": "United Kingdom","republic of ireland": "Ireland","kingdom of denmark": "Denmark","the bahamas": "Bahamas","republic of the congo": "Republic of the Congo","nord-kivu": "DR Congo","adamawa": "Nigeria","port harcourt": "Nigeria","belo horizonte": "Brazil","birigüi": "Brazil","guarujá": "Brazil","paraíba": "Brazil","rio de janeiro": "Brazil","são paulo": "Brazil","vila velha": "Brazil","bogotá": "Colombia","cali": "Colombia","medellín": "Colombia","lima": "Peru","mazatlan": "Mexico","new spain": "Mexico","táchira": "Venezuela","berlin": "Germany","hamburg": "Germany","bayern": "Germany","nordrhein-westfalen": "Germany","east germany": "Germany","principality of reuss-gera": "Germany","carolingian empire": "Switzerland","auvergne-rhône-alpes": "France","bouches-du-rhône": "France","clermont-ferrand": "France","lyon": "France","val-de-marne": "France","catalonia": "Spain","crown of aragon": "Spain","carini": "Italy","imola": "Italy","salzburg": "Austria","austrian empire": "Austria","rheinfelden": "Switzerland","dutch republic": "Netherlands","prince-bishopric of liège": "Belgium","tsardom of russia": "Russia","west ukrainian people's republic": "Ukraine","sofia": "Bulgaria","zagreb": "Croatia","san ġwann": "Malta","kokkola": "Finland","edmonton": "Canada","ontario": "Canada","winnipeg": "Canada","johannesburg": "South Africa","lusaka": "Zambia","nairobi": "Kenya","cairo": "Egypt","tehran": "Iran","sydney": "Australia","earth": "","[worldwide]": "","uk": "United Kingdom", "kingdom of the netherlands": "Netherlands", "democratic republic of the congo": "DR Congo", "dr congo": "DR Congo", "ivory coast": "Côte d'Ivoire", "côte d’ivoire": "Côte d'Ivoire", "people's republic of china": "China", "czechia": "Czech Republic", "accra": "Ghana", "santo domingo": "Dominican Republic", "thiruvananthapuram": "India", "kilkenny": "Ireland", "congo - kinshasa": "DR Congo", "south korea": "South Korea"}
SUB_CC = {"Nigerian": "Nigeria", "Ghanaian": "Ghana", "South African": "South Africa", "Brazilian Gospel": "Brazil"}


def country(a, yt):
    raw = (a.get("country") or "").strip()
    low = raw.lower()
    if low in US_WORDS:
        return "United States"
    if raw and "/" not in raw and "[" not in raw:
        return FIX.get(low, raw)
    if yt:
        return "United States" if yt.lower() in US_WORDS else FIX.get(yt.lower(), yt)
    if raw and "/" in raw:
        first = raw.split("/")[0].strip()
        if first.lower() not in ("latin america", "us", "usa"):
            return FIX.get(first.lower(), first)
    return SUB_CC.get(a.get("subgenre", ""), "")


LANG_CC = {"Portuguese": "Brazil Portugal Angola Mozambique", "Spanish": "Mexico Spain Argentina Colombia Chile Peru Venezuela Guatemala Honduras El Salvador Nicaragua Costa Rica Panama Cuba Dominican Republic Puerto Rico Ecuador Bolivia Paraguay Uruguay",
           "French": "France Belgium Côte d'Ivoire Cameroon Haiti Senegal Madagascar Benin Togo Burkina Faso Gabon Rwanda Burundi", "Lingala": "DR Congo Congo", "German": "Germany Austria Switzerland",
           "Dutch": "Netherlands", "Korean": "South Korea", "Japanese": "Japan", "Indonesian": "Indonesia", "Chinese": "China Taiwan Hong Kong", "Italian": "Italy", "Polish": "Poland",
           "Romanian": "Romania Moldova", "Russian": "Russia", "Ukrainian": "Ukraine", "Finnish": "Finland", "Norwegian": "Norway", "Swedish": "Sweden", "Danish": "Denmark", "Hungarian": "Hungary", "Czech": "Czech Republic"}
CC_LANG = {"Republic of the Congo": "Lingala"}
for _l, _cs in LANG_CC.items():
    for _c in re.findall(r"Côte d'Ivoire|DR Congo|Dominican Republic|Puerto Rico|Costa Rica|El Salvador|South Korea|Hong Kong|Czech Republic|Burkina Faso|\w+", _cs):
        CC_LANG[_c] = _l
ENGLISH = {"United States", "United Kingdom", "Canada", "Australia", "New Zealand", "Ireland", "Northern Ireland", "Nigeria", "Ghana", "South Africa", "Jamaica", "Uganda", "Kenya", "Zambia", "Zimbabwe", "Philippines", "Trinidad and Tobago", "Bahamas", "Barbados", "Liberia", "Sierra Leone", "Malawi", "Botswana", "Namibia", "Singapore", ""}


def language(a, cn):
    """The artist's main singing language: the lang column if set, else from genre and country."""
    if (a.get("lang") or "").strip():
        return a["lang"].strip()
    if a["genre"] == "Latin":
        return "Portuguese" if cn in ("Brazil", "Portugal") else "Spanish"
    if cn in CC_LANG:
        return CC_LANG[cn]
    return "English" if cn in ENGLISH else ""


SEP = re.compile(r"\s+[-–—|]\s+")
CRED = re.compile(r"\s+(?:ft\.?|feat\.?|featuring|x|&|vs\.?|and|with)\s+|\s*,\s*", re.I)
TAGS = re.compile(r"[\(\[][^\)\]]*(?:official|lyric|audio|video|visuali|hd|4k|music)[^\)\]]*[\)\]]", re.I)


def nrm(t):
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", t)


def remap_hubs(artists, snaps):
    """Label, promo and mix channels (hub=1 in artists.csv) are not artists themselves: each upload
    is credited to the tracked artist named in its title, or, for an "Artist - Song" title naming
    someone we don't track yet, to a new profile for that artist. Channels that post their own
    music under titles like "Song | Christian EDM" are artists, not hubs."""
    hubs = {k for k, a in artists.items() if a.get("hub")}
    sp = ROOT / "data/discover_skip.txt"  # never-add names never get an auto profile either (artist audit, Dec 20)
    skip = {nrm(l) for l in sp.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")} if sp.exists() else set()
    names = {}
    for k, a in artists.items():
        if k not in hubs:
            names.setdefault(nrm(a["artist"]), k)

    def credit(t, hub):
        """The tracked artist named in the title, on either side of the " - " (main artist first)."""
        t = re.sub(r"^\s*(?:\d{1,3}|[A-D]\d)\s*[.)-]\s*", "", t)  # leading track numbers like "13. Tau - Song"
        for part in SEP.split(t)[:3]:
            for name in CRED.split(part.strip()):
                n = nrm(name.strip(" []()"))
                if len(n) >= 3 and n in names:
                    return names[n]
        # A label upload in the usual "Artist - Song" form by an artist we don't track yet: give them a profile.
        parts = re.split(r"\s+[-–—]\s+", t, maxsplit=1)
        if len(parts) == 2:
            first = CRED.split(parts[0].strip())[0].strip(" []()")
            n = nrm(first)
            if n in skip or re.search(r"podcast|folge|episode|serie\b|predigt|andacht", t, re.I):
                return None
            if 3 <= len(n) <= 30 and not re.search(r"\bmix\b|album|playlist|hour|\d{4}", first, re.I):
                key = "x-" + n
                if key not in artists:
                    h = artists[hub]
                    artists[key] = {"key": key, "artist": first, "genre": h["genre"], "subgenre": "", "country": "", "channel_id": "", "channel_url": "", "hub": "", "via": h["artist"]}
                    names[n] = key
                return key
        return None

    out = []
    for s in snaps:
        m = {}
        for k, vids in s["artists"].items():
            if k in hubs:
                for v in vids:
                    to = credit(v["t"], k)
                    if to:
                        m.setdefault(to, []).append({**v, "via": k})
            else:
                m.setdefault(k, []).extend(vids)
        out.append({**s, "artists": m})
    return out


def song_rules(snaps):
    """Crossover artists (Philip, Dec 22): data/song_move.csv (from,title regex,to) first moves matching uploads to
    another artist (Jesus Is Born songs on KanyeWestVEVO -> Sunday Service Choir); data/song_keep.csv (key,titles)
    then keeps only the listed songs for that artist (Jesus Is King only, Oak Ridge Boys gospel only, ...).
    Past snapshots too, so their other songs never chart."""
    mp, kp = ROOT / "data/song_move.csv", ROOT / "data/song_keep.csv"
    moves = [(r["from"], re.compile(r["title"], re.I), r["to"]) for r in csv.DictReader(mp.open(encoding="utf-8"))] if mp.exists() else []
    keep = {}
    for r in csv.DictReader(kp.open(encoding="utf-8")) if kp.exists() else []:
        keep[r["key"]] = {nrm(t) for t in r["titles"].split("|") if nrm(t)}

    def ok(k, v):
        names = keep[k]
        t = TAGS.sub("", v["t"])
        parts = [nrm(re.split(r"\s+(?:ft\.?|feat\.?|featuring|with)\s+|\(", p_, flags=re.I)[0]) for p_ in SEP.split(t)]
        return any(p_ in names for p_ in parts if p_)

    for s_ in snaps:
        a = s_["artists"]
        for fr, rx, to in moves:
            if fr in a:
                mv = [v for v in a[fr] if rx.search(v["t"])]
                if mv:
                    a[fr] = [v for v in a[fr] if not rx.search(v["t"])]
                    a.setdefault(to, []).extend(mv)
        for k in keep:
            if k in a:
                a[k] = [v for v in a[k] if ok(k, v)]
    return snaps


def core(x):
    """The song's own title, without the artist name, featured artists or tags like (Official Video),
    so the same song uploaded on different channels can be counted as one."""
    a = nrm(x["a"])
    t = TAGS.sub("", x["t"])
    parts = [p for p in SEP.split(t) if nrm(p)]
    left = [p for p in parts if nrm(CRED.split(p.strip())[0]) != a and nrm(p) != a]
    # Only strip the artist when their name is really there; otherwise keep the whole title.
    t = left[0] if len(parts) > 1 and 0 < len(left) < len(parts) else t
    t = re.split(r"\s+(?:ft\.?|feat\.?|featuring)\s+|\(\s*(?:ft\.?|feat\.?)", t, flags=re.I)[0]
    return nrm(t)


def merge(songs):
    groups = {}
    for x in songs:
        groups.setdefault((x["k"], core(x) or x["id"]), []).append(x)
    out = []
    for (k, c), g in groups.items():
        if len(g) == 1:
            out.append(g[0])
            continue
        # Show the artist's own upload (title, video) when there is one; Topic art tracks only add their views.
        g.sort(key=lambda y: (bool(y.get("tp")), -y["v"]))
        top = dict(g[0])
        top["v"] = sum(y["v"] for y in g)
        top["sc"] = sum(y["sc"] for y in g)
        if top["w"] is not None:
            top["w"] = sum(y["w"] or 0 for y in g)
        top.update({"u": len(g), "mid": f"m:{k}:{c}", "ids": [y["id"] for y in g], "d": min(y["d"] for y in g), "p": max(y["p"] for y in g)})
        out.append(top)
    return out


def song_ok(v):
    # Topic art tracks (YouTube Music) are always songs, titled with just the song name.
    return not v["sh"] and not NON.search(v["t"]) and not (TALK.search(v["t"]) and not SONGY.search(v["t"])) and not MIXES.search(v["t"]) and (MUS.search(v["t"]) or v.get("tp"))


def load(p):
    return json.loads(p.read_text(encoding="utf-8"))


def main():
    artists = {r["key"]: r for r in csv.DictReader(open(ROOT / "data/artists.csv", encoding="utf-8"))}
    snaps = [load(p) for p in sorted((ROOT / "data/snapshots").glob("*.json"))]
    # Name changes (data/aliases.csv): an old name's own profile (old_key) folds into the current one, so its
    # uploads, views and chart history stay with the artist. The old channel is still fetched (row kept in artists.csv).
    alp = ROOT / "data/aliases.csv"
    ALI = [r for r in csv.DictReader(open(alp, encoding="utf-8"))] if alp.exists() else []
    FK, OLDK = {}, {}
    for r in ALI:
        if r["key"] not in artists:
            continue
        if not (r.get("note") or "").startswith("Short name"):  # a short name still in use is not shown as "formerly"
            FK.setdefault(r["key"], []).append(r["former"])
        o = r.get("old_key") or ""
        if o and o in artists and o != r["key"]:
            OLDK[o] = r["key"]
    for o, n in OLDK.items():
        for s_ in snaps:
            ov = s_["artists"].pop(o, None)
            if ov:
                cur = s_["artists"].setdefault(n, [])
                ids = {v["id"] for v in cur}
                cur.extend(v for v in ov if v["id"] not in ids)
        del artists[o]
    # Artists taken out of artists.csv (e.g. not Christian) drop out of every chart, past snapshots too.
    # Videos taken off TORCH one at a time (data/video_skip.txt, Philip Dec 21) drop out everywhere, past snapshots too.
    vsp = ROOT / "data/video_skip.txt"
    VSKIP = {l.split("#")[0].strip() for l in vsp.read_text(encoding="utf-8").splitlines() if l.split("#")[0].strip()} if vsp.exists() else set()
    for s_ in snaps:
        s_["artists"] = {k: [x for x in v if x.get("id") not in VSKIP] for k, v in s_["artists"].items() if k in artists}
    snaps = remap_hubs(artists, snaps)
    snaps = song_rules(snaps)
    latest = snaps[-1]
    # The weekly chart closes on Fridays: it compares the latest Friday snapshot with the one a week before.
    fridays = [s for s in snaps if d(s["date"]).weekday() == 4]
    cur = fridays[-1] if fridays else latest
    today = d(cur["date"])
    prev = next((s for s in reversed(snaps) if (today - d(s["date"])).days >= 5), None)
    pv = {v["id"]: v["v"] for vids in (prev["artists"].values() if prev else []) for v in vids}
    mode = "weekly" if prev else "first"
    # Views on every video on each day we have, for the daily and monthly charts.
    views = {s["date"]: {v["id"]: v["v"] for vids in s["artists"].values() for v in vids} for s in snaps}
    for p in sorted((ROOT / "data/daily").glob("*.json.gz")):
        views.setdefault(p.name[:10], json.loads(gzip.decompress(p.read_bytes())))

    cp = ROOT / "data/countries.json"
    CC = json.loads(cp.read_text(encoding="utf-8")) if cp.exists() else {}
    CN = {k: country(a, CC.get(a["channel_id"], "")) for k, a in artists.items()}
    LN = {k: language(a, CN[k]) for k, a in artists.items()}

    def sub(a):
        return a["subgenre"] if a["genre"] in SUBS and a["subgenre"] else ""

    # Featured artists (Philip, Dec 18): tracked artists credited on a song link to their profiles, and the
    # song also charts in their genres (a gospel song featuring Lecrae shows on Hip-Hop too).
    FN = {}
    for fk, fa in artists.items():
        n = nrm(fa["artist"])
        if len(n) >= 4 and not fa.get("hub") and not fk.startswith("x-"):
            FN.setdefault(n, fk)
    FEATG = re.compile(r"[\(\[]\s*(?:feat\.?|ft\.?|featuring|with|w/)\s+([^\)\]]+)[\)\]]|\s(?:feat\.?|ft\.?|featuring)\s+([^\(\[\|\-–]+)", re.I)

    def feats(t, k, g):
        names = [m.group(1) or m.group(2) for m in FEATG.finditer(t)]
        parts = SEP.split(t)
        if len(parts) > 1:
            names.append(parts[0])
        out = []
        for chunk in names:
            for nm in CRED.split(chunk.strip()):
                fk = FN.get(nrm(re.sub(r"^(?:feat\.?|ft\.?|featuring)\s+", "", nm.strip(" []()"), flags=re.I)))
                if fk and fk != k and fk not in out:
                    out.append(fk)
        if not out:
            return {}
        r = {"f": [[fk, artists[fk]["artist"]] for fk in out[:4]]}
        if g != "Christmas":
            g2 = sorted({artists[fk]["genre"] for fk in out} - {g, "Christmas", ""})
            if g2:
                r["g2"] = g2
        return r

    LYRH = []  # lyric videos (each upload on its own, before merging), from the latest rank() call

    def rank(cur, pv, prev_date):
        """Songs and artists ranked by views gained since prev_date, or by views per day when there is no earlier snapshot."""
        today = d(cur["date"])
        songs, arts = [], []
        for k, vids in cur["artists"].items():
            a = artists.get(k)
            if not a:
                continue

            def xm(v):
                if XMAS.search(v["t"]):
                    return {"g": "Christmas", "s": "", "xm": 1, **feats(v["t"], k, "Christmas")}
                if EDM.search(v["t"]) and a["genre"] != "Electronic & Dance":
                    return {"g": "Electronic & Dance", "s": "", **feats(v["t"], k, "Electronic & Dance")}
                return feats(v["t"], k, a["genre"])
            base = {"k": k, "a": a["artist"], "g": a["genre"], "s": sub(a), "cn": CN[k], "ln": LN[k]}
            total, n, best = 0, 0, None
            for v in vids:
                if not song_ok(v):
                    continue
                age = max((today - d(v["p"])).days, 2)
                if prev_date:
                    if v["id"] in pv:
                        gain = max(v["v"] - pv[v["id"]], 0)
                    elif d(v["p"]) > d(prev_date):
                        gain = v["v"]
                    else:
                        continue
                    if True:  # every song counts, old or new (Philip, Dec 21); catalog.py adds older songs to the snapshot
                        songs.append({**base, **xm(v), "id": v["id"], "t": v["t"][:110], "v": v["v"], "w": gain, "d": age, "p": v["p"], "sc": gain, **({"tp": 1} if v.get("tp") else {})})
                    total += gain
                else:
                    total += v["v"]  # all-time artist chart before the first weekly close: every song counts
                    if True:  # every song counts here too (Philip, Dec 21): no 45-day cap before the first weekly close
                        songs.append({**base, **xm(v), "id": v["id"], "t": v["t"][:110], "v": v["v"], "w": None, "d": age, "p": v["p"], "sc": round(v["v"] / age)})
                n += 1
                if not best or v["v"] > best["v"]:
                    best = v
            if n and total > 0 and not a.get("hub"):
                arts.append({**base, "c": CN[k], "ch": f"https://www.youtube.com/channel/{a['channel_id']}", "sc": total, "n": n, "top": best["t"][:90] if best else ""})
        LYRH[:] = sorted((dict(x) for x in songs if LYRIC.search(x["t"])), key=lambda x: -x["sc"])
        songs = merge(songs)
        songs.sort(key=lambda x: -x["sc"])
        arts.sort(key=lambda x: -x["sc"])
        return songs, arts

    songs, arts = rank(cur, pv, prev["date"] if prev else None)
    MID = {i: x["mid"] for x in songs if "mid" in x for i in x["ids"]}

    hp = ROOT / "data/history.json"
    hist = json.loads(hp.read_text(encoding="utf-8")) if hp.exists() else {}
    for key, days in hist.items():  # old-name keys in past artist charts now mean the current profile
        if key.startswith(("artists:", "shorts:artists")):
            for t, l in days.items():
                if any(x in OLDK for x in l):
                    out = []
                    for x in l:
                        x = OLDK.get(x, x)
                        if x not in out:
                            out.append(x)
                    days[t] = out
    day = cur["date"]

    deep = {}  # positions 101-1000 of every chart, kept apart so the pages everyone opens stay small (v2_data.py ships them)

    def chart(key, lst, idf, at=None):
        at = at or day
        full = [dict(x) for i, x in enumerate(lst[:DEEP]) if i < TOP * 2 or x["sc"] > 0]  # no views gained = no deep position
        lst = full[:TOP * 2]
        h = hist.setdefault(key, {})
        h[at] = [idf(x) for x in lst[:TOP]]
        dates = sorted(x for x in h if x < at)
        pos = {}  # id -> its position on every saved date
        for t in sorted(h):
            for n, i_d in enumerate(h[t]):
                pos.setdefault(i_d, {}).setdefault(t, n + 1)
        for x in full:
            p = pos.get(idf(x), {})
            x["lw"] = p.get(dates[-1]) if dates else None
            ranks = list(p.values())
            x["pk"] = min(ranks) if ranks else None
            x["wk"] = len(ranks)
        if len(full) > TOP:
            deep[key] = [dict(x) for x in full[TOP:] if x["sc"] > 0]
        return lst

    data = {"asof": day, "mode": mode, "prev": prev["date"] if prev else None, "subs": SUBS, "genres": GENRES, "songs": {}, "artists": {}}
    for g in GENRES:
        data["songs"][g] = chart(f"songs:{g}", [x for x in songs if (g == "All" and (not x.get("xm") or xmas_season(today))) or x["g"] == g or g in x.get("g2", ())], lambda x: x.get("mid", x["id"]))
        data["artists"][g] = chart(f"artists:{g}", [x for x in arts if g == "All" or x["g"] == g], lambda x: x["k"])
    # Lyric video chart (Philip, Dec 21): each lyric video on its own, ranked like the song charts. site/lyrics.json
    # Every lyric video from our artists counts (Philip, Dec 21): videos in the snapshot are ranked by views gained,
    # the rest of each channel's full video list (site/videos, from the videos branch) by its average views per day
    # over the same span. Videos with 100K+ views are in the snapshot already (catalog.py), so they get real gains.
    span = max((today - d(prev["date"])).days, 1) if prev else 1
    pool = {x["id"]: x for x in LYRH if not NOLYR.search(x["t"])}
    vdir = ROOT / "site/videos"
    for k, a in artists.items():
        f = vdir / f"a-{k}.json"
        if a.get("hub") or not f.exists():
            continue
        try:
            vl = [x for x in json.loads(f.read_text(encoding="utf-8")) if x.get("id") not in VSKIP]
        except Exception:
            continue
        for v in vl:
            if v.get("id") in pool or not v.get("p") or not LYRIC.search(v.get("t", "")) or NOLYR.search(v["t"]):
                continue
            if not song_ok({"sh": (v.get("d") or 999) <= 60, "t": v["t"], "tp": 1}):
                continue
            age = max((today - d(v["p"])).days, 2)
            g = "Christmas" if XMAS.search(v["t"]) else ("Electronic & Dance" if EDM.search(v["t"]) else a["genre"])
            x = {"k": k, "a": a["artist"], "g": g, "s": "" if g != a["genre"] else sub(a), "cn": CN[k], "ln": LN[k], "id": v["id"], "t": v["t"][:110], "v": v["v"], "w": None, "d": age, "p": v["p"], "sc": round(v["v"] / age * span)}
            if g == "Christmas":
                x["xm"] = 1
            pool[v["id"]] = x
    lyrl = sorted(pool.values(), key=lambda x: (-x["sc"], -x["v"]))
    lyrl = chart("lyrics", lyrl, lambda x: x["id"]) + [dict(x) for x in lyrl[TOP * 2:3000]]
    lyr = []
    for x in lyrl[:3000]:
        lyr.append({kk: x[kk] for kk in ("k", "a", "g", "s", "cn", "ln", "id", "t", "v", "w", "p", "xm", "g2", "lw", "pk", "wk") if kk in x and (x[kk] is not None or kk == "w")})
    (ROOT / "site/lyrics.json").write_text(json.dumps({"asof": cur["date"], "n": len(pool), "l": lyr}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    LYK = {}
    for x in lyr:
        LYK.setdefault(x["k"], []).append(x)
    # Shorts chart: artists' Shorts from the last 30 days, by views gained this week
    # (or views per day before there is a week to compare), plus artists by Shorts views.
    sh, sa = [], {}
    for k, vids in cur["artists"].items():
        a = artists.get(k)
        if not a or a.get("hub"):
            continue
        for v in vids:
            if not v.get("sh") or not v.get("p"):
                continue
            age = max((today - d(v["p"])).days, 1)
            if age > 30:
                continue
            gain = max(v["v"] - pv[v["id"]], 0) if prev and v["id"] in pv else (v["v"] if prev and d(v["p"]) > d(prev["date"]) else None)
            sc = gain if gain is not None else v["v"] / age
            x = {"k": k, "a": a["artist"], "g": a["genre"], "s": sub(a), "cn": CN[k], "ln": LN[k], "id": v["id"], "t": v["t"], "v": v["v"], "w": gain, "d": age, "p": v["p"], "sc": round(sc)}
            sh.append(x)
            t = sa.setdefault(k, {"k": k, "a": a["artist"], "g": a["genre"], "s": sub(a), "c": CN[k], "sc": 0, "n": 0, "top": v["t"], "tv": -1})
            t["sc"] += round(gain if gain is not None else v["v"])
            t["n"] += 1
            if v["v"] > t["tv"]:
                t["top"], t["tv"] = v["t"], v["v"]
    sh.sort(key=lambda x: -x["sc"])
    sal = sorted(sa.values(), key=lambda x: -x["sc"])
    for t in sal:
        t.pop("tv", None)
    data["shorts"] = chart("shorts", sh, lambda x: x["id"])[:100]
    data["sartists"] = chart("shorts:artists", sal, lambda x: x["k"])[:100]
    data["shorts_n"] = len(sal)
    # Country charts: the same charts, limited to artists from that country.
    cnt = {}
    for x in arts:
        if x["cn"]:
            cnt[x["cn"]] = cnt.get(x["cn"], 0) + 1
    regions = [c for c, n in sorted(cnt.items(), key=lambda kv: -kv[1]) if n >= 5]
    lcnt = {}
    for x in arts:
        if x.get("ln"):
            lcnt[x["ln"]] = lcnt.get(x["ln"], 0) + 1
    langs = [l for l, n in sorted(lcnt.items(), key=lambda kv: -kv[1]) if n >= 5]
    data["regions"], data["langs"], data["rsongs"], data["rartists"] = regions, langs, {}, {}
    in_r = lambda x, c: x.get("ln") == c[5:] if c.startswith("lang:") else x["cn"] == c
    regions = regions + ["lang:" + l for l in langs]
    for c in regions:
        rs, ra = [x for x in songs if in_r(x, c)], [x for x in arts if in_r(x, c)]
        data["rsongs"][c], data["rartists"][c] = {}, {}
        for g in GENRES:
            ls = [x for x in rs if (g == "All" and (not x.get("xm") or xmas_season(today))) or x["g"] == g or g in x.get("g2", ())]
            la = [x for x in ra if g == "All" or x["g"] == g]
            if ls or la:
                data["rsongs"][c][g] = chart(f"songs:{g}@{c}", ls, lambda x: x.get("mid", x["id"]))[:100]
                data["rartists"][c][g] = chart(f"artists:{g}@{c}", la, lambda x: x["k"])[:100]
    # Daily and monthly charts: the latest snapshot against the day before and about 30 days before.
    # They keep their own history (a daily chart's "last week" is yesterday). World charts only.
    data["periods"] = {}
    ld = d(latest["date"])
    lat_songs = None
    for per, lo, hi in (("day", 1, 3), ("month", 28, 35)):
        first = min(views) if views else None  # day 1 holds lifetime totals, never a baseline (Philip, Dec 21)
        back = [t for t in views if lo <= (ld - d(t)).days <= hi and t != first]
        if not back:
            continue
        t0 = max(back)
        ps, pa = rank(latest, views[t0], t0)
        if per == "day":
            lat_songs = ps
        pdat = {"asof": latest["date"], "prev": t0, "songs": {}, "artists": {}}
        for g in GENRES:
            pdat["songs"][g] = chart(f"{per}:songs:{g}", [x for x in ps if (g == "All" and (not x.get("xm") or xmas_season(ld))) or x["g"] == g or g in x.get("g2", ())], lambda x: x.get("mid", x["id"]), latest["date"])[:100]
            pdat["artists"][g] = chart(f"{per}:artists:{g}", [x for x in pa if g == "All" or x["g"] == g], lambda x: x["k"], latest["date"])[:100]
        pdat["rsongs"], pdat["rartists"] = {}, {}
        for c in regions:
            rs, ra = [x for x in ps if in_r(x, c)], [x for x in pa if in_r(x, c)]
            pdat["rsongs"][c], pdat["rartists"][c] = {}, {}
            for g in GENRES:
                ls = [x for x in rs if (g == "All" and (not x.get("xm") or xmas_season(ld))) or x["g"] == g or g in x.get("g2", ())]
                la = [x for x in ra if g == "All" or x["g"] == g]
                if ls or la:
                    pdat["rsongs"][c][g] = chart(f"{per}:songs:{g}@{c}", ls, lambda x: x.get("mid", x["id"]), latest["date"])[:100]
                    pdat["rartists"][c][g] = chart(f"{per}:artists:{g}@{c}", la, lambda x: x["k"], latest["date"])[:100]
        data["periods"][per] = pdat
    if lat_songs is None:
        lat_songs = songs if latest is cur else rank(latest, {}, None)[0]
    data["fresh"] = sorted([x for x in lat_songs if x["d"] <= 14], key=lambda x: x["p"], reverse=True)[:150]
    (ROOT / "data/deep.json").write_text(json.dumps(deep, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    data["counts"] = {"artists": len(artists), "channels": len(latest["artists"]), "videos": sum(len(v) for v in latest["artists"].values())}

    # Artist pages: every song seen in any snapshot, where they chart now, and their history.
    adir = ROOT / "site/artists"
    shutil.rmtree(adir, ignore_errors=True)
    adir.mkdir(parents=True)
    hdates = {key: sorted(v) for key, v in hist.items()}

    def series(key, i_d):
        return [[t, hist[key][t].index(i_d) + 1 if i_d in hist[key][t] else None] for t in hdates.get(key, [])]

    def place(key, i_d):
        ds = hdates.get(key, [])
        ranks = [hist[key][t].index(i_d) + 1 for t in ds if i_d in hist[key][t]]
        if not ranks:
            return None
        now = hist[key][day].index(i_d) + 1 if i_d in hist[key].get(day, []) else None
        return {"now": now, "pk": min(ranks), "wk": len(ranks)}

    # Artist facts (Philip, Dec 21): Wikidata (born / formed, where, Wikipedia page) + MusicBrainz (band members, links). Both CC0.
    WDF = (json.loads((ROOT / "data/wikidata.json").read_text(encoding="utf-8")).get("f") or {}) if (ROOT / "data/wikidata.json").exists() else {}
    MBF = json.loads((ROOT / "data/mb.json").read_text(encoding="utf-8")) if (ROOT / "data/mb.json").exists() else {}

    dfp = ROOT / "data/death_fix.txt"
    DEATH_FIX = {l.split("#")[0].strip() for l in dfp.read_text(encoding="utf-8").splitlines() if l.split("#")[0].strip()} if dfp.exists() else set()

    abp = ROOT / "data/artist_about.csv"
    ABOUT = {r["key"]: r["about"] for r in csv.DictReader(abp.open(encoding="utf-8"))} if abp.exists() else {}

    def facts_of(k):
        f, m, out = WDF.get(k) or {}, MBF.get(k) or {}, {}
        person = bool(f.get("h")) or m.get("ty") == "Person"
        if person:
            if f.get("b") or (m.get("b") if m.get("ty") == "Person" else ""):
                out["born"] = f.get("b") or m.get("b")
            if f.get("bp") or m.get("ba"):
                out["bp"] = f.get("bp") or m.get("ba")
            if (f.get("x") or m.get("e")) and k not in DEATH_FIX:  # data/death_fix.txt: keys wrongly marked as passed away (no LEGACY badge)
                out["died"] = f.get("x") or m.get("e")
        else:
            if f.get("fd") or m.get("b"):
                out["formed"] = f.get("fd") or m.get("b")
            if f.get("fl") or m.get("ba") or m.get("ar"):
                out["fl"] = f.get("fl") or m.get("ba") or m.get("ar")
            if f.get("en") or m.get("e"):
                out["ended"] = f.get("en") or m.get("e")
        if f.get("ws") and not out.get("formed") and not out.get("born"):
            out["active"] = f["ws"][:4] + ("–" + f["we"][:4] if f.get("we") else "")
        if f.get("wp"):
            out["wp"] = f["wp"]
        if m.get("id"):
            out["mb"] = m["id"]
        if f.get("q"):
            out["wd"] = f["q"]
        return out

    # Group members (Philip, Dec 22): data/members.json from scripts/members.py. Groups list their members, and each
    # member with a TORCH profile lists the groups ("Member of").
    mfp = ROOT / "data/members.json"
    MEM = {g: [m for m in l] for g, l in ((json.loads(mfp.read_text(encoding="utf-8")).get("g") or {}) if mfp.exists() else {}).items() if g in artists}
    GRP = {}
    for g in sorted(MEM, key=lambda x: (not x.startswith("the"), x)):
        for m in MEM[g]:
            if m.get("k") in artists:
                nm = re.sub(r"^the ", "", artists[g]["artist"].lower())
                l = GRP.setdefault(m["k"], [])
                if all(x["nm"] != nm for x in l):  # "Cross Movement" and "The Cross Movement" are one group
                    l.append({"k": g, "n": artists[g]["artist"], "nm": nm, **({"e": 1} if m.get("e") else {})})

    index = []
    DIRX = []  # artist directory (#directory): key, sub-genre, all-time views; the rest comes from data.json index
    cwp = ROOT / "data/news_common_names.txt"
    CWN = {l.strip() for l in cwp.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")} if cwp.exists() else set()
    sop = ROOT / "data/socials.json"
    SO = {c: {k: v for k, v in x.items() if k not in ("d", "e", "lt", "v")} for c, x in (json.loads(sop.read_text()) if sop.exists() else {}).items()}
    avp = ROOT / "data/avatars.json"
    AV = json.loads(avp.read_text()) if avp.exists() else {}
    data["av"] = {k: AV[a["channel_id"]] for k, a in artists.items() if AV.get(a["channel_id"])}
    # No YouTube channel (or no channel photo): use the artist's Deezer photo, marked "dz:" (site AVU() knows it).
    for k in artists:
        if k in data["av"]:
            continue
        f = ROOT / "site/disco" / f"{k}.json"
        if f.exists():
            try:
                pc = json.loads(f.read_text(encoding="utf-8")).get("pc")
            except ValueError:
                pc = None
            if pc:
                data["av"][k] = "dz:" + pc
    ALLTALK = []
    for k, a in artists.items():
        if a.get("hub"):
            continue
        allv, views, vhist, talks = {}, [], {}, {}
        per = []  # (date, {video id: views}) for each snapshot that has this artist
        for s in snaps:
            vids = s["artists"].get(k) or []
            tot = 0
            seen = {}
            for v in vids:
                if not song_ok(v):
                    if not v["sh"] and not MIXES.search(v["t"]) and (TALK.search(v["t"]) or re.search(r"\?|\bw/ |\b(?:explains?|answers?|addresses|challenged|shares|says|asked|reacts?|vlog)\b", v["t"], re.I)) and not re.search(r"lyric|official (?:music )?video|\(audio\)|visuali[sz]er|acoustic|\(live", v["t"], re.I):
                        talks[v["id"]] = {"id": v["id"], "t": v["t"][:140], "p": v["p"], "v": v["v"], "w": (v["v"] - pv[v["id"]]) if prev and v["id"] in pv else None}
                    continue
                allv[v["id"]] = {"id": v["id"], "t": v["t"], "p": v["p"], "v": v["v"]}
                vhist.setdefault(v["id"], []).append([s["date"], v["v"]])
                tot += v["v"]
                seen[v["id"]] = v["v"] or 0
            if vids:
                per.append((s["date"], seen))
        # Same-video growth (Dec 22 hotfix): the newest point is the artist's real total; each earlier point is that
        # total minus the views gained since, counting only videos seen on both dates. Before, totals jumped
        # whenever TORCH found more of an artist's videos (Forrest Frank showed +121M since Dec 18; real ~1.3M).
        if per:
            tot = sum(per[-1][1].values())
            views = [[per[-1][0], tot]]
            for (d0, a0), (_, a1) in zip(reversed(per[:-1]), reversed(per[1:])):
                tot -= sum(max(0, a1[i] - a0[i]) for i in a1.keys() & a0.keys())
                views.insert(0, [d0, tot])
        for x in LYK.get(k, []):  # lyric videos from the full video list get a song page too
            if x["id"] not in allv:
                allv[x["id"]] = {"id": x["id"], "t": x["t"], "p": x["p"], "v": x["v"]}
        g = a["genre"]
        tracks = []
        # Song pages: rank history per chart, plus view history for charting songs and the 25 most viewed.
        topv = {x["id"] for x in sorted(allv.values(), key=lambda x: -x["v"])[:25]}
        for v in sorted(allv.values(), key=lambda x: x["p"], reverse=True):
            c = {}
            for key, label in ((f"songs:{g}", f"{g} Hot 50"), ("songs:Christmas", "Christmas Hot 50"), ("songs:All", "Torch Hot 100")):
                i_d = MID.get(v["id"], v["id"])
                p = place(key, i_d)
                if p:
                    c[label] = {**p, "h": series(key, i_d)[-52:]}
            p = place("lyrics", v["id"])  # Lyric videos chart (Philip, Dec 21: show it on the artist profile)
            if p:
                c["Lyric Videos"] = {**p, "h": series("lyrics", v["id"])[-52:]}
            t = {**v, "w": (v["v"] - pv[v["id"]]) if prev and v["id"] in pv else None, "c": c}
            if c or v["id"] in topv:
                t["vh"] = vhist.get(v["id"], [])[-60:]
            tracks.append(t)
        charts = {}
        for key, label in ((f"artists:{g}", f"Top {g} Artists"), ("artists:All", "Top Artists, all genres")):
            p = place(key, k)
            if p:
                charts[label] = {**p, "h": series(key, k)}
        tl = sorted(talks.values(), key=lambda x: x["p"], reverse=True)[:60]
        for x in tl:
            ALLTALK.append({**x, "k": k, "a": a["artist"]})
        page = {"tk": tl, "fk": FK.get(k, []), "ok": [o for o, n in OLDK.items() if n == k], "so": SO.get(a["channel_id"], {}), "k": k, "a": a["artist"], "g": g, "s": sub(a), "c": CN[k], "ch": f"https://www.youtube.com/channel/{a['channel_id']}" if a["channel_id"] else "", "im": AV.get(a["channel_id"], "") or data["av"].get(k, ""), "charts": charts, "views": views, "songs": tracks}
        bio = facts_of(k)
        if bio:
            page["bio"] = bio
        if ABOUT.get(k):
            page["about"] = ABOUT[k]  # data/artist_about.csv: a short note (crossover artists: why only some songs are listed)
        if MEM.get(k):
            page["mem"] = [{kk: vv for kk, vv in m.items() if kk != "k" or vv in artists} for m in MEM[k]]
        if GRP.get(k):
            page["grp"] = [{kk: vv for kk, vv in x.items() if kk != "nm"} for x in GRP[k]]
        (adir / f"{k}.json").write_text(json.dumps(page, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        DIRX.append([k, sub(a) or "", sum((t.get("v") or 0) for t in tracks if isinstance(t, dict))])
        index.append({"k": k, "a": a["artist"], "g": g, "c": CN[k], "l": LN[k], **({"cw": 1} if k in CWN else {}), **({"fk": FK[k]} if FK.get(k) else {}), **({} if a["channel_id"] or tracks else {"nc": 1})})
    data["index"] = sorted(index, key=lambda x: x["a"].lower())
    (ROOT / "site/directory.json").write_text(json.dumps(DIRX, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    # Artist talks & podcasts chart for the Creators page: views gained this week (total views on the first week).
    rec = [x for x in ALLTALK if (today - d(x["p"])).days <= 120]
    data["talks"] = sorted(rec, key=lambda x: -(x["w"] if x["w"] is not None else x["v"]))[:100]
    data["alk"] = OLDK  # old profile links (#artist-<old_key>) open the current profile
    # Every tracked song, for the site search (loaded only when someone searches).
    seen, sidx = set(), []
    for k, vids in latest["artists"].items():
        if k not in artists:
            continue
        for v in vids:
            if v["id"] not in seen and song_ok(v):
                seen.add(v["id"])
                sidx.append([v["id"], v["t"][:110], k, v["v"], v["p"]])
    sidx.sort(key=lambda x: -x[3])
    (ROOT / "site/search.json").write_text(json.dumps(sidx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    hp.write_text(json.dumps(hist, separators=(",", ":")), encoding="utf-8")
    (ROOT / "site/data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{day} ({mode}): {len(songs)} songs, {len(arts)} artists, {len(index)} artist pages")


if __name__ == "__main__":
    main()


def stamp_ui():
    """Stamp the page with a version so open copies reload when it changes, and count site versions:
    every time the page's code changes, the beta number goes up by one (Beta 0.6.1, 0.6.2 ...), shown on the
    logo, in the footer and on every feedback report. data/version.json keeps the count. Nightly chart data
    alone doesn't change the number."""
    import hashlib, re as _re
    f = ROOT / "site/index.html"
    h = f.read_text(encoding="utf-8")
    base = _re.sub(r"const UI='[^']*'", "const UI='dev'", h, count=1)
    base = _re.sub(r"const VER='[^']*'", "const VER='dev'", base, count=1)
    base = _re.sub(r'<small id="bver">[^<]*</small>', '<small id="bver">Beta</small>', base, count=1)
    base = _re.sub(r"window\.V2V='[^']*'", "window.V2V='dev'", base)
    base = _re.sub(r'(v2/shell\.(?:css|js))\?v=[^"]*', r'\1?v=dev', base)
    sha = hashlib.sha1(base.encode())
    for x in sorted((ROOT / "site/v2").glob("*.*")):  # the V2 files count as page code too
        sha.update(x.read_bytes())
    v = sha.hexdigest()[:10]
    vp = ROOT / "data/version.json"
    ver = json.loads(vp.read_text(encoding="utf-8")) if vp.exists() else {"major": "0.6", "n": 0, "ui": ""}
    # The major number lives in data/version_major.txt, which jobs never write, so a job saving an old version.json
    # can't roll it back (that happened Dec 21: 0.7 went back to 0.6). A new major starts the count again at 0.
    mp = ROOT / "data/version_major.txt"
    major = mp.read_text(encoding="utf-8").strip() if mp.exists() else ver.get("major", "0.6")
    if ver.get("major") != major:
        ver = {**ver, "major": major, "n": 0, "ui": v, "since": date.today().isoformat()}
        vp.write_text(json.dumps(ver, indent=1), encoding="utf-8")
    if ver.get("ui") != v:
        ver = {**ver, "n": ver.get("n", 0) + 1, "ui": v, "since": date.today().isoformat()}
        vp.write_text(json.dumps(ver, indent=1), encoding="utf-8")
    label = f"{ver['major']}.{ver['n']}"
    out = base.replace("const UI='dev'", f"const UI='{v}'", 1).replace("const VER='dev'", f"const VER='{label}'", 1)
    out = out.replace('<small id="bver">Beta</small>', f'<small id="bver">Beta {label}</small>', 1)
    out = out.replace("window.V2V='dev'", f"window.V2V='{v}'").replace(".css?v=dev", f".css?v={v}").replace(".js?v=dev", f".js?v={v}")
    f.write_text(out, encoding="utf-8")
    (ROOT / "site/ui.txt").write_text(v, encoding="utf-8")


if __name__ == "__main__":
    stamp_ui()
