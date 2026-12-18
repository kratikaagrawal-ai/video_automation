"""Step 2: Claude picks the day's three topics from what research found."""
from __future__ import annotations
import json

import llm
import series

PROMPT = """TASK:select_topics
You plan three short vertical finance reels (Instagram/YouTube Shorts) for {brand}, an
Indian finance-education brand. Audience: Indian beginners, Hindi/Hinglish. Education only,
never investment advice.

Today is {date}. Candidate items found today (index, kind, source, how old, title):
{candidates}

{teaching_rule}

Pick exactly three reels:
1. "teaching"  - a basic, evergreen trading/finance concept taught step by step.
2. "news"      - the most exciting real news item from the candidates (kind=news) that a beginner
                 can understand. It MUST come from the candidates: give its source_index.
3. "trending"  - something trending right now (prefer kind=trend, else the hottest news topic)
                 explained in the simplest "what is it and why is everyone talking about it" way.
                 Give source_index if it comes from a candidate.

Rules: no named stock "buy/sell" angles, no predictions, no return promises. Exciting is fine,
misleading is not. Do not use the same story for news and trending.
FRESHNESS: a reel about old news causes public backlash. Prefer items under 24 hours old and NEVER pick one older
than 36 hours. Prefer stories confirmed by an official source (RBI, SEBI, NSE, BSE, PIB) or reported by several
publishers; avoid rumours, "sources say", leaks and predictions. The picks are fact-checked again in code afterwards.

Reply with ONE JSON object only:
{{"picks":[
 {{"type":"teaching","topic":"...","angle":"one line on how to teach it","why":"..."}},
 {{"type":"news","topic":"...","source_index":0,"angle":"...","why":"..."}},
 {{"type":"trending","topic":"...","source_index":0,"angle":"...","why":"..."}}
]}}"""


def select(candidates: list[dict], date: str, day: int | None = None) -> list[dict]:
    s = series.get(day) if day else series.next_pending()
    if s:
        rule = (f'The "teaching" reel is FIXED: it is Day {s["day"]} of {s["of"]} of the series '
                f'"{s["series"]}" and its topic is "{s["topic"]}". Use exactly that topic.')
    else:
        rule = 'The "teaching" topic is your choice: one basic concept a beginner should learn.'
    lines = "\n".join(f'{c["index"]}. [{c["kind"]}] {c["source"]} ({c.get("age_hours", "?")}h old): {c["title"]}' for c in candidates)
    data = llm.ask_json(PROMPT.format(brand="MySamriddhi", date=date, candidates=lines or "(none found)",
                                      teaching_rule=rule))
    picks = {p["type"]: p for p in data.get("picks", [])}
    missing = [t for t in ("teaching", "news", "trending") if t not in picks]
    if missing:
        raise llm.LLMError(f"topic selection missing: {missing}")
    by_index = {c["index"]: c for c in candidates}
    out = []
    for t in ("teaching", "news", "trending"):
        p = picks[t]
        src = by_index.get(p.get("source_index"))
        p["source"] = src
        if t == "teaching" and s:
            p["topic"] = s["topic"]
            p["series"] = s
        out.append(p)
    return out
