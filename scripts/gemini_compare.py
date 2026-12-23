"""Side-by-side test (Philip, Dec 21): read the same church services with Gemini 3.5 Flash and 3.1 Flash-Lite and
compare with the service's own song list (chapters), so Philip can pick the model before the full queue runs.

python scripts/gemini_compare.py  -> data/gemini_model_test.json (songs, start times, tokens, cost per model).
Uses the same prompt, frame rate and parts (first hour + last 20 minutes) as gemini_setlists.py.
"""
import json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gemini_setlists as g  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
# Services with a known song list: Gateway and Harvest have the church's own chapter times, Bellevue has the times
# from Philip's first Gemini report (checked against the video).
TESTS = {
    "tENdnNJdXHM": ("Gateway Church Candlelight", [(0, "Joy to the World"), (126, "Joyful, Joyful, We Adore Thee"), (481, "Carols Medley"), (884, "King of Kings"), (884, "Agnus Dei"),
                    (1049, "O Come, All Ye Faithful"), (1539, "Somewhere in My Memory"), (1896, "A Baby Was Born"), (2720, "Prepare Him Room"), (4084, "O Holy Night"),
                    (4421, "Silent Night"), (4671, "Go, Tell It on the Mountain")]),
    "Imrs4nilRok": ("Harvest Christmas Special", [(51, "O Come, All Ye Faithful"), (245, "O Holy Night"), (2385, "Joy to the World"), (2582, "O Come, O Come, Emmanuel"),
                    (2925, "Angels We Have Heard on High"), (3176, "For God Is With Us"), (3388, "Burn the Ships"), (3715, "Little Drummer Boy")]),
}
MODELS = ["gemini-3.5-flash", "gemini-3.1-flash-lite"]


def key(t):
    return g.re.sub(r"[^a-z0-9]", "", t.lower().replace("&", "and"))


def main():
    import ytpause
    if ytpause.GEMINI_VIDEO:
        return ytpause.note("Gemini setlist model test")
    extra = [v for v in sys.argv[1:] if len(v) == 11]
    for v in extra:
        TESTS.setdefault(v, (v, []))
    stat = g.yt_status(list(TESTS)) or {}
    res = {}
    for v, (name, truth) in TESTS.items():
        state, dur, title = stat.get(v, ("ok", 0, ""))
        if not dur:
            print(f"{name}: no length from YouTube, skipped")
            continue
        parts = [(0, min(g.FIRST, dur))]
        if dur > g.FIRST + 300:
            parts.append((max(g.FIRST, dur - g.LAST), dur))
        res[v] = {"name": title or name, "dur": dur, "truth": [[s, t] for s, t in truth], "models": {}}
        for m in MODELS:
            g.MODELS[:] = [m]
            before = json.loads(g.SPEND.read_text()) if g.SPEND.exists() else {"usd": 0}
            songs, tok = [], 0
            try:
                for a, b in parts:
                    got, t = g.ask(v, a, b)
                    tok += t
                    songs += [[int(x.get("start") or 0), g.tidy(x["title"])] for x in got]
            except RuntimeError as e:
                res[v]["models"][m] = {"error": str(e)[:200]}
                continue
            after = json.loads(g.SPEND.read_text())
            tk = {key(t): s for s, t in truth}
            hits, wrong, offs = 0, [], []
            for s, t in sorted(songs):
                k = key(t)
                m2 = next((kk for kk in tk if kk and (kk == k or (len(k) > 5 and (kk.startswith(k) or k.startswith(kk))))), None)
                if m2:
                    hits += 1
                    offs.append(abs(s - tk[m2]))
                else:
                    wrong.append(t)
            res[v]["models"][m] = {"songs": sorted(songs), "found": hits, "of": len(truth), "not_in_list": wrong,
                                   "median_time_off_s": sorted(offs)[len(offs) // 2] if offs else None,
                                   "within_60s": sum(1 for o in offs if o <= 60), "tokens": tok,
                                   "usd": round(after.get("usd", 0) - before.get("usd", 0), 4)}
            print(name, m, json.dumps(res[v]["models"][m])[:400])
    (ROOT / "data/gemini_model_test.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
