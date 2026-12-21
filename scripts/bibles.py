"""Public-domain Bibles in other languages for the Bible reader: site/bible/<code>/<n>.json (one book per file,
same shape as the KJV files: chapters -> verses) plus site/bible/versions.json (code, name, language, book names).

Source: github.com/seven1m/open-bibles (only the files listed there as Public Domain). Run once by hand
(python scripts/bibles.py); the texts never change, so the workflow doesn't run it.
"""
import html, json, re, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://raw.githubusercontent.com/seven1m/open-bibles/master/"
# code, file, short name, full name, language (as TORCH names it), browser language codes
VERSIONS = [
    # English: no browser languages, so KJV stays the default for English visitors (Philip, Dec 21)
    ("bsb", "eng-bsb.usfx.xml", "BSB", "Berean Standard Bible (English)", "English", []),
    ("rv1909", "spa-rv1909.usfx.xml", "RV1909", "Reina-Valera 1909", "Spanish", ["es"]),
    ("bpm", "por-bpm.usfx.xml", "BPM", "Bíblia Portuguesa Mundial", "Portuguese", ["pt"]),
    ("lut1912", "deu-luther1912.osis.xml", "LUT1912", "Lutherbibel 1912", "German", ["de"]),
    ("sv1637", "dut-statenvertaling.zefania.xml", "SV", "Statenvertaling", "Dutch", ["nl"]),
    ("riv1924", "ita-riveduta.osis.xml", "RIV", "Riveduta (Luzzi, 1924)", "Italian", ["it"]),
    ("krv", "kor-korean.osis.xml", "KRV", "개역한글 (Korean Revised Version)", "Korean", ["ko"]),
    ("swahili", "swa-swahili.osis.xml", "SUV", "Biblia Takatifu (Swahili)", "Swahili", ["sw"]),
    ("adb", "tgl-tagalog.osis.xml", "ADB", "Ang Dating Biblia (Tagalog)", "Tagalog", ["tl", "fil"]),
    ("cuvs", "chi-cuv-simp.usfx.xml", "CUV", "和合本 (Chinese Union Version)", "Chinese", ["zh"]),
    # Added Dec 21 (Philip: "go for it"). French and Arabic come from Beblia (both marked Public Domain there).
    ("lsg", "https://raw.githubusercontent.com/Beblia/Holy-Bible-XML-Format/master/FrenchBible.xml", "LSG", "Louis Segond 1910", "French", ["fr"]),
    ("svd", "https://raw.githubusercontent.com/Beblia/Holy-Bible-XML-Format/master/ArabicSVDBible.xml", "SVD", "ترجمة فاندايك (Van Dyck, 1865)", "Arabic", ["ar"]),
    ("synodal", "rus-synodal.zefania.xml", "SYN", "Синодальный перевод (Russian Synodal)", "Russian", ["ru", "uk", "be"]),
    ("rccv", "ron-rccv.usfx.xml", "RCCV", "Biblia Cornilescu (Romanian)", "Romanian", ["ro"]),
    ("gdanska", "pol-gdanska.osis.xml", "BG", "Biblia Gdańska (Polish)", "Polish", ["pl"]),
    ("karoli", "hun-karoli.osis.xml", "KAR", "Károli Biblia (Hungarian)", "Hungarian", ["hu"]),
    ("bkr", "cze-bkr.zefania.xml", "BKR", "Bible kralická (Czech)", "Czech", ["cs", "sk"]),
    ("cadman", "vie-cadman.osis.xml", "VI1934", "Kinh Thánh 1934 (Vietnamese Cadman)", "Vietnamese", ["vi"]),
    ("kougo", "jpn-kougo.osis.xml", "口語訳", "口語訳 (Japanese Kougo)", "Japanese", ["ja"]),
    ("cuvt", "chi-cuv.usfx.xml", "CUV繁", "和合本 繁體 (Chinese Union, Traditional)", "Chinese (Traditional)", []),
    ("danish", "dan-danish.osis.xml", "DA1931", "Danish Bible (1931/1907)", "Danish", ["da"]),
    ("norwegian", "nor-norwegian.osis.xml", "NO", "Norwegian Bible", "Norwegian", ["no", "nb", "nn"]),
    ("swedish", "swe-swedish.osis.xml", "SV1917", "Swedish Bible", "Swedish", ["sv"]),
    ("finnish", "fin-biblia.osis.xml", "FI", "Finnish Bible", "Finnish", ["fi"]),
    ("vulgate", "lat-clementine.usfx.xml", "VUL", "Clementine Vulgate (Latin)", "Latin", []),
    ("asv", "eng-asv.zefania.xml", "ASV", "American Standard Version (1901)", "English", []),
    ("web", "eng-web.usfx.xml", "WEB", "World English Bible", "English", []),
    ("dra", "eng-dra.usfx.xml", "DRA", "Douay-Rheims 1899 (Catholic)", "English", []),
]
BOOKS = {
    "es": "Génesis|Éxodo|Levítico|Números|Deuteronomio|Josué|Jueces|Rut|1 Samuel|2 Samuel|1 Reyes|2 Reyes|1 Crónicas|2 Crónicas|Esdras|Nehemías|Ester|Job|Salmos|Proverbios|Eclesiastés|Cantares|Isaías|Jeremías|Lamentaciones|Ezequiel|Daniel|Oseas|Joel|Amós|Abdías|Jonás|Miqueas|Nahúm|Habacuc|Sofonías|Hageo|Zacarías|Malaquías|Mateo|Marcos|Lucas|Juan|Hechos|Romanos|1 Corintios|2 Corintios|Gálatas|Efesios|Filipenses|Colosenses|1 Tesalonicenses|2 Tesalonicenses|1 Timoteo|2 Timoteo|Tito|Filemón|Hebreos|Santiago|1 Pedro|2 Pedro|1 Juan|2 Juan|3 Juan|Judas|Apocalipsis",
    "pt": "Gênesis|Êxodo|Levítico|Números|Deuteronômio|Josué|Juízes|Rute|1 Samuel|2 Samuel|1 Reis|2 Reis|1 Crônicas|2 Crônicas|Esdras|Neemias|Ester|Jó|Salmos|Provérbios|Eclesiastes|Cânticos|Isaías|Jeremias|Lamentações|Ezequiel|Daniel|Oseias|Joel|Amós|Obadias|Jonas|Miqueias|Naum|Habacuque|Sofonias|Ageu|Zacarias|Malaquias|Mateus|Marcos|Lucas|João|Atos|Romanos|1 Coríntios|2 Coríntios|Gálatas|Efésios|Filipenses|Colossenses|1 Tessalonicenses|2 Tessalonicenses|1 Timóteo|2 Timóteo|Tito|Filemom|Hebreus|Tiago|1 Pedro|2 Pedro|1 João|2 João|3 João|Judas|Apocalipse",
    "de": "1. Mose|2. Mose|3. Mose|4. Mose|5. Mose|Josua|Richter|Rut|1. Samuel|2. Samuel|1. Könige|2. Könige|1. Chronik|2. Chronik|Esra|Nehemia|Ester|Hiob|Psalmen|Sprüche|Prediger|Hoheslied|Jesaja|Jeremia|Klagelieder|Hesekiel|Daniel|Hosea|Joel|Amos|Obadja|Jona|Micha|Nahum|Habakuk|Zefanja|Haggai|Sacharja|Maleachi|Matthäus|Markus|Lukas|Johannes|Apostelgeschichte|Römer|1. Korinther|2. Korinther|Galater|Epheser|Philipper|Kolosser|1. Thessalonicher|2. Thessalonicher|1. Timotheus|2. Timotheus|Titus|Philemon|Hebräer|Jakobus|1. Petrus|2. Petrus|1. Johannes|2. Johannes|3. Johannes|Judas|Offenbarung",
    "it": "Genesi|Esodo|Levitico|Numeri|Deuteronomio|Giosuè|Giudici|Rut|1 Samuele|2 Samuele|1 Re|2 Re|1 Cronache|2 Cronache|Esdra|Neemia|Ester|Giobbe|Salmi|Proverbi|Ecclesiaste|Cantico dei Cantici|Isaia|Geremia|Lamentazioni|Ezechiele|Daniele|Osea|Gioele|Amos|Abdia|Giona|Michea|Naum|Abacuc|Sofonia|Aggeo|Zaccaria|Malachia|Matteo|Marco|Luca|Giovanni|Atti|Romani|1 Corinzi|2 Corinzi|Galati|Efesini|Filippesi|Colossesi|1 Tessalonicesi|2 Tessalonicesi|1 Timoteo|2 Timoteo|Tito|Filemone|Ebrei|Giacomo|1 Pietro|2 Pietro|1 Giovanni|2 Giovanni|3 Giovanni|Giuda|Apocalisse",
}
BOOKS["fr"] = "Genèse|Exode|Lévitique|Nombres|Deutéronome|Josué|Juges|Ruth|1 Samuel|2 Samuel|1 Rois|2 Rois|1 Chroniques|2 Chroniques|Esdras|Néhémie|Esther|Job|Psaumes|Proverbes|Ecclésiaste|Cantique des cantiques|Ésaïe|Jérémie|Lamentations|Ézéchiel|Daniel|Osée|Joël|Amos|Abdias|Jonas|Michée|Nahum|Habacuc|Sophonie|Aggée|Zacharie|Malachie|Matthieu|Marc|Luc|Jean|Actes|Romains|1 Corinthiens|2 Corinthiens|Galates|Éphésiens|Philippiens|Colossiens|1 Thessaloniciens|2 Thessaloniciens|1 Timothée|2 Timothée|Tite|Philémon|Hébreux|Jacques|1 Pierre|2 Pierre|1 Jean|2 Jean|3 Jean|Jude|Apocalypse"
BOOKS["ar"] = "التكوين|الخروج|اللاويين|العدد|التثنية|يشوع|القضاة|راعوث|صموئيل الأول|صموئيل الثاني|الملوك الأول|الملوك الثاني|أخبار الأيام الأول|أخبار الأيام الثاني|عزرا|نحميا|أستير|أيوب|المزامير|الأمثال|الجامعة|نشيد الأنشاد|إشعياء|إرميا|مراثي إرميا|حزقيال|دانيال|هوشع|يوئيل|عاموس|عوبديا|يونان|ميخا|ناحوم|حبقوق|صفنيا|حجي|زكريا|ملاخي|متى|مرقس|لوقا|يوحنا|أعمال الرسل|رومية|كورنثوس الأولى|كورنثوس الثانية|غلاطية|أفسس|فيلبي|كولوسي|تسالونيكي الأولى|تسالونيكي الثانية|تيموثاوس الأولى|تيموثاوس الثانية|تيطس|فليمون|العبرانيين|يعقوب|بطرس الأولى|بطرس الثانية|يوحنا الأولى|يوحنا الثانية|يوحنا الثالثة|يهوذا|رؤيا يوحنا"
USFX = "GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO ECC SNG ISA JER LAM EZK DAN HOS JOL AMO OBA JON MIC NAM HAB ZEP HAG ZEC MAL MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH 1TI 2TI TIT PHM HEB JAS 1PE 2PE 1JN 2JN 3JN JUD REV".split()
OSIS = "Gen Exod Lev Num Deut Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Esth Job Ps Prov Eccl Song Isa Jer Lam Ezek Dan Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal Matt Mark Luke John Acts Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess 1Tim 2Tim Titus Phlm Heb Jas 1Pet 2Pet 1John 2John 3John Jude Rev".split()


def clean(t):
    t = re.sub(r"<(f|x|note|fig|rem)\b[^>]*?(?:/>|>.*?</\1>)", "", t, flags=re.S)
    t = re.sub(r"<[^>]+>", "", t)
    t = re.sub(r"\s+", " ", html.unescape(t)).strip()
    return re.sub(r"\s+([,.;:!?])", r"\1", t)


def put(bible, b, c, v, text):
    if b is None or not text:
        return
    ch = bible[b]
    while len(ch) < c:
        ch.append([])
    vs = ch[c - 1]
    while len(vs) < v:
        vs.append("")
    vs[v - 1] = (vs[v - 1] + " " + text).strip()


def parse_usfx(x, bible, names):
    for m in re.finditer(r'<book id="(\w+)"[^>]*>(.*?)</book>', x, re.S):
        if m.group(1) not in USFX:
            continue
        b, body = USFX.index(m.group(1)), m.group(2)
        h = re.search(r"<h>(.*?)</h>", body)
        if h:
            names[b] = clean(h.group(1))
        c, cur = 0, None
        for t in re.split(r"(<c id=\"\d+\"[^>]*/>|<v id=\"\d+\"[^>]*/>|<ve\s*/>)", body):
            mc, mv = re.match(r'<c id="(\d+)"', t), re.match(r'<v id="(\d+)"', t)
            if mc:
                c, cur = int(mc.group(1)), None
            elif mv:
                cur = int(mv.group(1))
            elif t.startswith("<ve"):
                cur = None
            elif c and cur:
                put(bible, b, c, cur, clean(t))


def parse_osis(x, bible, names):
    for m in re.finditer(r"<div[^>]*type=['\"]book['\"][^>]*osisID=['\"](\w+)['\"][^>]*>(.{0,600})", x, re.S):
        if m.group(1) in OSIS:
            t = re.search(r"<title[^>]*>(.*?)</title>", m.group(2), re.S)
            if t:
                names[OSIS.index(m.group(1))] = clean(t.group(1))
    parts = re.split(r"(<verse\b[^>]*>)", x)
    for i in range(1, len(parts), 2):
        tag = parts[i]
        m = re.search(r"osisID=['\"](\w+)\.(\d+)\.(\d+)", tag)
        if not m or "eID=" in tag or m.group(1) not in OSIS:
            continue
        text = re.split(r"<chapter\b[^>]*eID|<div\b", parts[i + 1])[0]
        put(bible, OSIS.index(m.group(1)), int(m.group(2)), int(m.group(3)), clean(text))


def parse_zefania(x, bible, names):
    for m in re.finditer(r'<BIBLEBOOK[^>]*bnumber="(\d+)"[^>]*>(.*?)</BIBLEBOOK>', x, re.S):
        b = int(m.group(1)) - 1
        if not 0 <= b < 66:
            continue
        bn = re.search(r'bname="([^"]+)"', m.group(0)[:200])
        if bn:
            names[b] = bn.group(1)
        for c in re.finditer(r'<CHAPTER[^>]*cnumber="(\d+)"[^>]*>(.*?)</CHAPTER>', m.group(2), re.S):
            for v in re.finditer(r'<VERS[^>]*vnumber="(\d+)"[^>]*>(.*?)</VERS>', c.group(2), re.S):
                put(bible, b, int(c.group(1)), int(v.group(1)), clean(v.group(2)))


def parse_beblia(x, bible, names):
    """Beblia XML: <book number=".."><chapter number=".."><verse number="..">text</verse>."""
    for m in re.finditer(r'<book number="(\d+)"[^>]*>(.*?)</book>', x, re.S):
        b = int(m.group(1)) - 1
        if not 0 <= b < 66:
            continue
        for c in re.finditer(r'<chapter number="(\d+)"[^>]*>(.*?)</chapter>', m.group(2), re.S):
            for v in re.finditer(r'<verse number="(\d+)"[^>]*>(.*?)</verse>', c.group(2), re.S):
                put(bible, b, int(c.group(1)), int(v.group(1)), clean(v.group(2)))


def main(only=None):
    out = ROOT / "site/bible"
    vp = out / "versions.json"
    vers = {v["code"]: v for v in json.loads(vp.read_text(encoding="utf-8"))} if vp.exists() else {}
    for code, f, short, full, lang, bl in VERSIONS:
        if only and code not in only:
            continue
        url = f if f.startswith("http") else BASE + f
        x = urllib.request.urlopen(url, timeout=120).read().decode("utf-8-sig", "ignore")
        bible, names = [[] for _ in range(66)], [""] * 66
        (parse_beblia if "Beblia" in url else parse_usfx if ".usfx." in f else parse_osis if ".osis." in f else parse_zefania)(x, bible, names)
        if bl and bl[0] in BOOKS:
            names = BOOKS[bl[0]].split("|")
        n = sum(1 for b in bible for c in b for v in c if v)
        nt = sum(1 for b in bible[:39] for c in b for v in c if v) < 1000
        if n < 7000:
            print(f"{code}: only {n} verses, skipped")
            continue
        d = out / code
        d.mkdir(parents=True, exist_ok=True)
        for i, b in enumerate(bible):
            (d / f"{i}.json").write_text(json.dumps(b, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        vers[code] = {**({"nt": 1} if nt else {}), "code": code, "ab": short, "n": full, "lang": lang, "bl": bl, "books": names, "src": url}
        print(f"{code}: {n} verses, {sum(1 for b in bible if b)} books")
    vp.write_text(json.dumps([vers[k] for k in sorted(vers)], ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:] or None)
