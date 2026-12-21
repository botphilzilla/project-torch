"""Greek and Hebrew words behind each verse, for the Bible reader's "Original words" option (Philip, Dec 21:
off by default, so the songs stay the main thing).

Source: STEPBible-Data (Tyndale House Cambridge, CC BY 4.0, credit "STEP Bible" linked to www.STEPBible.org):
TAHOT (Hebrew OT, Leningrad codex) and TAGNT (Greek NT; only words in the Textus Receptus, the KJV's Greek text).
English verse numbers are used where the Hebrew numbering differs.

Writes site/bible/orig/<n>.json: chapters -> verses -> words, each word [original, transliteration, English gloss,
Strong's number, dictionary form, meaning]. Run once by hand with the six files in a folder:
  python scripts/original_words.py /path/to/step-files
"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CODES = ("Gen Exo Lev Num Deu Jos Jdg Rut 1Sa 2Sa 1Ki 2Ki 1Ch 2Ch Ezr Neh Est Job Psa Pro Ecc Sng Isa Jer Lam Ezk Dan Hos "
         "Jol Amo Oba Jon Mic Nam Hab Zep Hag Zec Mal Mat Mrk Luk Jhn Act Rom 1Co 2Co Gal Eph Php Col 1Th 2Th 1Ti 2Ti Tit "
         "Phm Heb Jas 1Pe 2Pe 1Jn 2Jn 3Jn Jud Rev").split()
REF = re.compile(r"^([1-3A-Z][A-Za-z0-9]{2})\.(\d+)\.(\d+)(?:\([^)]*\))?#\d+")


def strong(s):
    m = re.search(r"([HG])0*(\d+)", s)
    return f"{m.group(1)}{m.group(2)}" if m else ""


def main(folder):
    out = [[] for _ in range(66)]
    for f in sorted(Path(folder).glob("*.txt")):
        greek = "TAGNT" in f.name
        for line in f.read_text(encoding="utf-8").splitlines():
            m = REF.match(line)
            if not m or m.group(1) not in CODES:
                continue
            c = line.split("\t")
            if greek:
                if len(c) < 6 or "TR" not in c[5]:
                    continue
                w = re.match(r"(.*?)\s*\((.*?)\)\s*$", c[1])
                word, tr = (w.group(1), w.group(2)) if w else (c[1], "")
                lem, _, mean = c[4].partition("=")
                row = [word.strip(" ,.;:·"), tr, c[2].strip(), strong(c[3]), lem.split(",")[0].strip(), mean.strip()]
            else:
                if len(c) < 5:
                    continue
                d = next((x for x in reversed(c) if "{" in x and "=" in x), "")
                dm = re.search(r"\{([HG]\d+\w?)=([^=]*)=([^}]*)\}", d)
                lem, mean = (dm.group(2), dm.group(3).split("»")[0].strip(": ")) if dm else ("", "")
                row = [c[1].replace("/", "").replace("\\", ""), c[2].replace("/", "").replace("\\", ""), re.sub(r"\s+", " ", c[3].replace("/", " ")).strip(),
                       strong(dm.group(1) if dm else c[4]), lem, mean]
            b, ch, v = CODES.index(m.group(1)), int(m.group(2)), max(1, int(m.group(3)))  # verse 0 = Psalm titles, kept with verse 1
            book = out[b]
            while len(book) < ch:
                book.append([])
            vs = book[ch - 1]
            while len(vs) < v:
                vs.append([])
            vs[v - 1].append(row)
    d = ROOT / "site/bible/orig"
    d.mkdir(parents=True, exist_ok=True)
    n = 0
    for i, book in enumerate(out):
        n += sum(len(v) for ch in book for v in ch)
        (d / f"{i}.json").write_text(json.dumps(book, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"original words: {n} words in {sum(1 for b in out if b)} books")


if __name__ == "__main__":
    main(sys.argv[1])
