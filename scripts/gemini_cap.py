"""One monthly spending cap for every Gemini job (Philip, Dec 22, after the $40 credit ran out on Dec 21).

Each job keeps its own log (data/gemini_spend_<job>.json, so parallel saves can't overwrite each other) with an
all-time "usd" and a per-month "m": {"YYYY-MM": usd}. Every job stops once all logs together reach the month's cap
(GEMINI_MONTH_CAP, default $20). Google Search grounding is counted at $14 per 1,000 searches, even where some are
free, so the real bill is never above what the cap thinks.
"""
import json, os
from datetime import datetime, timezone
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
CAP = float(os.environ.get("GEMINI_MONTH_CAP", "20"))


def month():
    return datetime.now(timezone.utc).strftime("%Y-%m")


def spent():
    """Dollars spent this month by all Gemini jobs together."""
    m = month()
    return sum(json.loads(p.read_text(encoding="utf-8")).get("m", {}).get(m, 0) for p in DATA.glob("gemini_spend*.json"))


def search_fee(j):
    """Google Search grounding: $0.014 per search query the model ran."""
    c = (j.get("candidates") or [{}])[0]
    return 0.014 * len((c.get("groundingMetadata") or {}).get("webSearchQueries") or [])


def add(sp, usd):
    """Add one call's cost to a log dict (all-time and this month)."""
    sp["usd"] = round(sp.get("usd", 0) + usd, 4)
    m = sp.setdefault("m", {})
    m[month()] = round(m.get(month(), 0) + usd, 4)
    return sp
