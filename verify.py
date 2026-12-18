"""Verification layer: no reel is made or posted from old, single-source or unchecked content.

Four gates, all automatic:

  1. FRESHNESS     a news/trending source older than MAX_AGE_HOURS (default 36) is rejected; a story with no
                   readable publish time is rejected (never "assumed to be new").
  2. CORROBORATION the story must be reported by at least 2 different publishers in the last 2 days, or come from an
                   official source (RBI, SEBI, NSE, BSE, PIB ...). Headlines from the other publishers are handed to the
                   script writer so numbers are cross-checked, and Claude checks that the outlets really agree
                   (same event, same numbers, not an old story re-posted, not a rumour).
  3. CLAIM CHECK   after the script is written, Claude lists every time-sensitive claim (rates, prices, limits, dates,
                   "today/yesterday") and flags the ones the SOURCE does not support. A high-severity flag holds the reel.
  4. POSTING GATE  `python verify.py --recheck output/<date>` re-runs freshness at the moment you are about to post.
                   A reel whose story has gone stale (default 36 h) is marked DO NOT POST.

A held reel never spends ElevenLabs credits. The reason is written to verification.json and summary.md.
Set VC_MAX_AGE_HOURS in .env to change the limit. In --mock mode every gate is skipped.
"""
from __future__ import annotations
import argparse
import datetime as dt
import json
import os
import pathlib
import re
import sys

import config

MAX_AGE_HOURS = float(os.environ.get("VC_MAX_AGE_HOURS", "36"))
OFFICIAL = ("rbi", "reserve bank", "sebi", "nse", "bse", "pib", "ministry", "cbdt", "income tax department",
            "npci", "amfi", "government of india", "nsdl", "cdsl", "irdai", "pfrda")
STOP = set("the a an and or of in on at to for from with by as is are was were be been it its this that these those "
           "after before over under into than then new says say said will may might can could how why what when who "
           "today now live latest news update updates amid india indian".split())

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))


# ------------------------------------------------------------------ helpers
def mocking() -> bool:
    return bool(os.environ.get("VC_MOCK"))


def parse_time(s) -> dt.datetime | None:
    if not s:
        return None
    try:
        d = dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def ref_time(date: str | None) -> dt.datetime:
    """'Now' for a normal run; the end of that day (IST) when a past --date is being rebuilt."""
    now = dt.datetime.now(dt.timezone.utc)
    if not date or date == now.astimezone(IST).date().isoformat():
        return now
    try:
        d = dt.datetime.fromisoformat(date).replace(hour=23, minute=59, tzinfo=IST)
        return min(d, now)
    except ValueError:
        return now


def age_hours(src: dict | None, ref: dt.datetime) -> float | None:
    t = parse_time((src or {}).get("published"))
    return None if t is None else round((ref - t).total_seconds() / 3600, 1)


def is_official(name: str) -> bool:
    n = (name or "").lower()
    return any(o in n for o in OFFICIAL)


def _tokens(title: str) -> list[str]:
    seen, out = set(), []
    for w in re.findall(r"[a-z0-9][a-z0-9.%]*", (title or "").lower()):
        if w in STOP or (len(w) < 3 and not w.isdigit()) or w in seen:
            continue
        seen.add(w)
        out.append(w)
    return out


def _same_story(a: str, b: str) -> bool:
    ta, tb = set(_tokens(a)), set(_tokens(b))
    if not ta or not tb:
        return False
    shared = len(ta & tb)
    return shared >= 3 and shared / min(len(ta), len(tb)) >= 0.4


# ------------------------------------------------------------------ gate 1 + 2: the story itself
def check_story(pick: dict, date: str) -> dict:
    """Freshness + corroboration of the source behind a news/trending pick. Returns a verification record."""
    rec = {"status": "verified", "reasons": [], "warnings": [], "age_hours": None, "publishers": [], "headlines": [],
           "checked_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "max_age_hours": MAX_AGE_HOURS}
    if mocking():
        rec["status"] = "skipped (mock)"
        return rec
    src = pick.get("source")
    if not src:
        rec.update(status="hold", reasons=["no source story is attached to this pick, so nothing can be verified"])
        return rec
    ref = ref_time(date)
    age = age_hours(src, ref)
    rec["age_hours"] = age
    if age is None:
        rec.update(status="hold", reasons=["the story has no readable publish time; it is never assumed to be new"])
        return rec
    if age < -1:
        rec["warnings"].append(f"publish time is {abs(age)}h in the future; check the source clock")
    if age > MAX_AGE_HOURS:
        rec.update(status="stale", reasons=[f"story is {age:.0f}h old (limit {MAX_AGE_HOURS:.0f}h): '{src.get('title', '')[:90]}'"])
        return rec
    # corroboration: other publishers on the same story, last 2 days
    pubs = {src.get("source", "")}
    heads = []
    try:
        import research
        query = " ".join(_tokens(src.get("title", ""))[:7])
        for h in research._gnews(query):
            if h["source"] != src.get("source") and _same_story(src.get("title", ""), h["title"]):
                pubs.add(h["source"])
                heads.append({"publisher": h["source"], "title": h["title"], "published": h["published"][:16]})
    except Exception as exc:
        rec.update(status="hold", reasons=[f"could not reach the news feeds to cross-check this story ({exc})"])
        return rec
    rec["publishers"] = sorted(p for p in pubs if p)
    rec["headlines"] = heads[:6]
    official = any(is_official(p) for p in pubs)
    if len(pubs) < 2 and not official:
        rec.update(status="hold", reasons=[f"only one publisher ({src.get('source')}) is reporting this; "
                                           f"at least 2 independent publishers or one official source are required"])
        return rec
    # Claude: do the outlets actually agree, and is it really new?
    try:
        import llm
        if llm.backend() != "mock":
            res = llm.ask_json(NEWS_CHECK.format(
                date=date, title=src.get("title", ""), publisher=src.get("source", ""), published=str(src.get("published", ""))[:16],
                summary=src.get("summary", ""),
                others="\n".join(f'- {h["publisher"]} ({h["published"]}): {h["title"]}' for h in heads) or "(none, official source)"))
            rec["claude"] = res
            if res.get("is_old_news_repost") or str(res.get("verdict", "")).lower() == "hold":
                rec.update(status="hold", reasons=[f"fact check: {res.get('reason', 'outlets disagree or story is not new')}"])
            elif res.get("conflicts"):
                rec["warnings"].append("outlets differ on: " + "; ".join(map(str, res["conflicts"]))[:300])
    except Exception as exc:
        rec["warnings"].append(f"AI fact check could not run ({exc}); the code checks passed")
    return rec


NEWS_CHECK = """TASK:verify_news
Today is {date} (India). An Indian finance-education brand wants to post a short reel about this story TODAY. A reel about
old, unconfirmed or wrong news damages the brand, so check carefully.

Main story: "{title}" ({publisher}, published {published} UTC). Notes: {summary}
Other outlets' headlines on the same topic:
{others}

Decide from these headlines only (do not use memory for facts after your training; if you cannot tell, say hold):
- same_event: do the headlines describe the same event?
- conflicts: list any numbers, names or dates that differ between outlets.
- is_old_news_repost: is this clearly an old event being re-reported (an anniversary, recap or explainer of an earlier event)?
- is_unconfirmed: is it a rumour, "sources say", leak, or a prediction rather than a confirmed event?
- verdict: "hold" if old-news repost, unconfirmed, outlets disagree on key numbers, or you cannot tell it is confirmed and current; else "ok".

Reply with ONE JSON object only:
{{"same_event":true,"conflicts":[],"is_old_news_repost":false,"is_unconfirmed":false,"verdict":"ok","reason":"one line"}}"""


def corroboration_block(pick: dict) -> str:
    """Extra text for the script writer: what other outlets reported, plus the freshness line."""
    rec = pick.get("verification") or {}
    out = ""
    if rec.get("age_hours") is not None:
        out += f"FRESHNESS: the source is {rec['age_hours']:.0f} hours old; say when it happened exactly as the Published date says.\n"
    if rec.get("headlines"):
        out += ("CROSS-CHECK (headlines of OTHER publishers on the same story; use a number only if it agrees with the SOURCE):\n"
                + "\n".join(f'- {h["publisher"]}: {h["title"]}' for h in rec["headlines"]) + "\n")
    return out


# ------------------------------------------------------------------ gate 3: time-sensitive claims in the finished script
CLAIM_CHECK = """TASK:verify_claims
Today is {date}. You are the fact-checker for a finance-education reel that will be posted in India. Old or wrong numbers
cause public backlash. Find every TIME-SENSITIVE claim in the narration: a rate, price, index level, limit, slab, fee, rule,
date, ranking, "today/yesterday/this week", or a statement about what a regulator "currently" requires.

{source_block}
Narration (scene by scene):
{narration}

For each time-sensitive claim decide if it is supported by the SOURCE above or is a hypothetical example introduced with
"मान लीजिए". Plain definitions (what repo rate means) are fine. Flag as "high" any real-world current fact that is NOT in the
SOURCE (it may be outdated), or wording like "today/आज" when the SOURCE is more than 1 day old, or a real number that
differs from the SOURCE. Flag "medium" for claims that are true but should carry "as of <date>".

Reply with ONE JSON object only:
{{"issues":[{{"severity":"high|medium|low","claim":"exact words","problem":"why it may be old or unsupported","fix":"what to do"}}],
 "verdict":"ok" or "hold"}}
Use "hold" if any high-severity issue exists."""


def check_script(script: dict, pick: dict, date: str) -> dict:
    rec = {"status": "verified", "reasons": [], "warnings": [], "issues": []}
    if mocking():
        rec["status"] = "skipped (mock)"
        return rec
    try:
        import llm
        import scriptgen
        if llm.backend() == "mock":
            rec["status"] = "skipped (mock)"
            return rec
        narration = "\n".join(f"{i + 1}. {sc.get('narration', '')}" for i, sc in enumerate(script.get("scenes", [])))
        res = llm.ask_json(CLAIM_CHECK.format(date=date, source_block=scriptgen._source_block(pick), narration=narration))
    except Exception as exc:
        rec["warnings"].append(f"claim check could not run ({exc})")
        rec["status"] = "unchecked"
        return rec
    rec["issues"] = res.get("issues", [])
    high = [i for i in rec["issues"] if str(i.get("severity", "")).lower() == "high"]
    if high or str(res.get("verdict", "")).lower() == "hold":
        rec["status"] = "hold"
        rec["reasons"] = [f'{i.get("claim", "")[:80]}: {i.get("problem", "")}' for i in high] or ["claim check says hold"]
    return rec


# ------------------------------------------------------------------ choosing a replacement story
def verify_picks(picks: list[dict], candidates: list[dict], date: str) -> list[dict]:
    """Check the news and trending picks. A story that fails is replaced by the freshest candidate that passes;
    if none passes the pick is marked held (no voice, no video, no credits spent)."""
    ref = ref_time(date)
    used = {id(p.get("source")) for p in picks}
    for p in picks:
        if p["type"] not in ("news", "trending"):
            continue
        rec = check_story(p, date)
        tried = 0
        if rec["status"] not in ("verified", "skipped (mock)"):
            why = "; ".join(rec["reasons"])
            print(f"   !! {p['type']}: '{p['topic']}' failed verification: {why}")
            taken = {(q.get("source") or {}).get("index") for q in picks if q is not p}
            pool = sorted((c for c in candidates if c.get("kind") == "news" and c.get("index") not in taken
                           and (age_hours(c, ref) or 1e9) <= MAX_AGE_HOURS),
                          key=lambda c: age_hours(c, ref) or 1e9)
            for c in pool:
                if tried >= 6:
                    break
                tried += 1
                trial = dict(p, source=c, topic=c["title"], angle="what happened, in simple words, and what a beginner should learn from it")
                r2 = check_story(trial, date)
                if r2["status"] == "verified":
                    print(f"   -> replaced with a verified story: {c['title'][:90]}")
                    p.update(source=c, topic=c["title"], angle=trial["angle"])
                    rec = dict(r2, replaced_because=why)
                    break
            else:
                rec["reasons"].append(f"no verified fresh replacement found after {tried} tries")
        p["verification"] = rec
    return picks


# ------------------------------------------------------------------ gate 4: re-check right before posting
def recheck(day_dir: pathlib.Path) -> int:
    """For every reel of a day: is the story still fresh NOW? Prints OK / DO NOT POST."""
    bad = 0
    now = dt.datetime.now(dt.timezone.utc)
    for sp in sorted(day_dir.glob("*/script.json")):
        script = json.loads(sp.read_text(encoding="utf-8"))
        kind = script.get("type")
        v = {}
        vp = sp.parent / "verification.json"
        if vp.exists():
            v = json.loads(vp.read_text(encoding="utf-8"))
        if v.get("final", {}).get("status") == "hold" or v.get("story", {}).get("status") in ("hold", "stale"):
            print(f"  {kind:9} DO NOT POST  held earlier: {'; '.join((v.get('story') or {}).get('reasons', []) or (v.get('script') or {}).get('reasons', []))[:160]}")
            bad += 1
            continue
        if kind in ("news", "trending"):
            age = age_hours(script.get("source"), now)
            if age is None:
                print(f"  {kind:9} DO NOT POST  no publish time on the source")
                bad += 1
            elif age > MAX_AGE_HOURS:
                print(f"  {kind:9} DO NOT POST  the story is now {age:.0f}h old (limit {MAX_AGE_HOURS:.0f}h): {script.get('topic', '')[:70]}")
                bad += 1
            else:
                print(f"  {kind:9} OK           story is {age:.0f}h old: {script.get('topic', '')[:70]}")
        else:
            print(f"  {kind:9} OK           evergreen; claim check: {(v.get('script') or {}).get('status', 'not recorded')}")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Re-check a day's reels for stale news before posting")
    ap.add_argument("--recheck", required=True, help="output/<date> folder")
    a = ap.parse_args()
    p = pathlib.Path(a.recheck)
    if not p.is_absolute():
        p = config.ROOT / p
    print(f"Posting check for {p.name} (limit {MAX_AGE_HOURS:.0f}h):")
    return recheck(p)


if __name__ == "__main__":
    sys.exit(main())
