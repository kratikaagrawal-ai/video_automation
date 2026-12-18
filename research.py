"""Step 1: what is happening in Indian finance and trading today?

Public RSS feeds only (no scraping, no logins):
  - Google News India, several finance/trading searches, last 2 days
  - RBI press releases
  - Google Trends daily trending searches for India, filtered to finance words
"""
from __future__ import annotations
import datetime as dt
import email.utils
import html
import re
import xml.etree.ElementTree as ET
from urllib.parse import quote_plus

import requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; finance-education-feed/1.0)"}
GNEWS = "https://news.google.com/rss/search?q={q}+when:2d&hl=en-IN&gl=IN&ceid=IN:en"
RBI_RSS = "https://www.rbi.org.in/pressreleases_rss.xml"
TRENDS = "https://trends.google.com/trending/rss?geo=IN"

QUERIES = [
    "Sensex Nifty today", "share market India", "stock market trading India",
    "RBI repo rate", "SEBI", "mutual fund SIP", "IPO India", "gold price India",
    "income tax India", "bitcoin India", "FII DII", "options trading F&O",
]
FIN_WORDS = ["sensex", "nifty", "share", "stock", "ipo", "rbi", "sebi", "mutual fund", "sip",
             "gold", "silver", "bitcoin", "crypto", "tax", "itr", "rupee", "bank", "loan",
             "market", "fund", "etf", "dividend", "budget", "gst", "inflation", "repo"]


def _get(url: str) -> bytes:
    r = requests.get(url, headers=UA, timeout=25)
    r.raise_for_status()
    return r.content


def _clean(t: str | None) -> str:
    t = re.sub(r"<[^>]+>", " ", html.unescape(t or ""))
    return re.sub(r"\s+", " ", t).strip()


def _when(s: str | None) -> str:
    try:
        d = email.utils.parsedate_to_datetime(s).astimezone(dt.timezone.utc)
    except (TypeError, ValueError):
        return ""  # unknown time: never pretend it is new (the story is dropped below)
    return d.isoformat()


def _items(xml: bytes) -> list[ET.Element]:
    return ET.fromstring(xml.lstrip(b"\xef\xbb\xbf")).findall("./channel/item")


def _gnews(query: str) -> list[dict]:
    out = []
    for it in _items(_get(GNEWS.format(q=quote_plus(query))))[:8]:
        raw = _clean(it.findtext("title"))
        title = raw.rsplit(" - ", 1)[0] if " - " in raw else raw
        out.append({"title": title, "source": _clean(it.findtext("source")) or "Google News",
                    "published": _when(it.findtext("pubDate")), "link": (it.findtext("link") or "").strip(),
                    "kind": "news", "summary": ""})
    return out


def _rbi() -> list[dict]:
    out = []
    for it in _items(_get(RBI_RSS))[:10]:
        out.append({"title": _clean(it.findtext("title")), "source": "RBI",
                    "published": _when(it.findtext("pubDate")), "link": (it.findtext("link") or "").strip(),
                    "kind": "news", "summary": _clean(it.findtext("description"))[:500]})
    return out


def _trends() -> list[dict]:
    out = []
    for it in _items(_get(TRENDS)):
        title = _clean(it.findtext("title"))
        if not any(w in title.lower() for w in FIN_WORDS):
            continue
        traffic = ""
        for child in it:
            if child.tag.endswith("approx_traffic"):
                traffic = (child.text or "").strip()
        out.append({"title": title, "source": "Google Trends India", "published": _when(it.findtext("pubDate")),
                    "link": (it.findtext("link") or "").strip(), "kind": "trend",
                    "summary": f"approx searches: {traffic}" if traffic else ""})
    return out


def collect(limit: int = 45) -> list[dict]:
    import os
    if os.environ.get("VC_MOCK"):
        import mock_data
        return mock_data.CANDIDATES
    jobs = [("rbi", _rbi), ("trends", _trends)] + [(q, (lambda q=q: _gnews(q))) for q in QUERIES]
    items, failed = [], []
    for name, fn in jobs:
        try:
            items += fn()
        except Exception as exc:  # one dead source must not stop the day
            failed.append(f"{name}: {exc}")
    seen, uniq = set(), []
    for it in sorted(items, key=lambda x: x["published"], reverse=True):
        key = re.sub(r"[^a-z0-9]", "", it["title"].lower())[:50]
        if key and key not in seen:
            seen.add(key)
            uniq.append(it)
    now = dt.datetime.now(dt.timezone.utc)
    fresh, dropped = [], 0
    for it in uniq:
        try:
            age = (now - dt.datetime.fromisoformat(it["published"])).total_seconds() / 3600
        except ValueError:  # no readable publish time
            dropped += 1
            continue
        if age > 48:  # hard stop here; verify.py applies the stricter 36 h rule to the chosen story
            dropped += 1
            continue
        it["age_hours"] = round(age, 1)
        fresh.append(it)
    if dropped:
        print(f"  research: dropped {dropped} item(s) that were undated or older than 48 hours")
    uniq = fresh[:limit]
    for i, it in enumerate(uniq):
        it["index"] = i
    if failed:
        print("  research: some sources failed:", "; ".join(failed)[:300])
    return uniq
