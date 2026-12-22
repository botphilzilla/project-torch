"""Switches for reading YouTube outside the Data API (data/youtube_pause.json).

pages        = youtube.com web pages (search results, channel and About pages, oEmbed)
rss          = youtube.com/feeds/videos.xml RSS feeds
gemini_video = Gemini reading YouTube videos (setlists, church video finder)

Philip (Dec 22, 2026): all three are paused until Google answers the YouTube API application.
While paused, scripts use the YouTube Data API (YOUTUBE_API_KEY) or skip the step.
"""
import json
from pathlib import Path

_F = Path(__file__).resolve().parent.parent / "data/youtube_pause.json"
try:
    _S = json.loads(_F.read_text(encoding="utf-8"))
except Exception:  # noqa: BLE001  a missing or broken file keeps everything paused (the safe side)
    _S = {}
PAGES = _S.get("pages", True) is not False
RSS = _S.get("rss", True) is not False
GEMINI_VIDEO = _S.get("gemini_video", True) is not False


def note(what):
    print(f"{what}: paused (data/youtube_pause.json) until Google answers the YouTube API application")
