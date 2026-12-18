"""The six reel formats. Each has a look (label + accent colour) and a guide the Script agent follows."""
from __future__ import annotations
import datetime as dt

REQUIRED_DISCLAIMER = "Education, not investment advice"

TEMPLATES = {
    "hidden_rule": {
        "label": "HIDDEN RULE", "accent": "#ffc83d", "scenes": (4, 7), "research": False,
        "guide": ("A rule most people do not know (RBI, SEBI, bank, tax). Hook = the rule's number as a fear/proof frame. "
                  "Scenes: hook, what the rule says (compare or big number), where to check it, what it means for you, closing."),
    },
    "scam_alert": {
        "label": "SCAM ALERT", "accent": "#ff5a63", "scenes": (4, 7), "research": False,
        "guide": ("A scam pattern, how it works, how to spot it, where to verify. Hook = a number from the scam (loss size from "
                  "an official source, or 'N signs'). Use a warning scene with mood worried. Never use the words guarantee / pakka / "
                  "risk free except to describe the scam without quoting a promise: write 'bade returns ka vaada' instead."),
    },
    "news_24h": {
        "label": "NEWS IN 24 HRS", "accent": "#5aa9ff", "scenes": (4, 7), "research": False,
        "guide": ("Something that happened in the last 24 hours (the source text is the ONLY source of facts). Hook = the headline number. "
                  "Scenes: what happened, what changed in plain words, who it touches, what to read next. No prediction."),
    },
    "ra_explains": {
        "label": "RA EXPLAINS", "accent": "#2ee6a6", "scenes": (4, 7), "research": True,
        "guide": ("A research-note style explainer by a SEBI-registered Research Analyst. The RA registration line is shown on screen "
                  "and in the caption. Say one thing we will not do (tips, guaranteed returns). Facts from the source only; no recommendation."),
    },
    "build_in_public": {
        "label": "BUILD IN PUBLIC", "accent": "#b48cff", "scenes": (4, 7), "research": False,
        "guide": ("Our own work, with a result number as the hook (e.g. '8 brokers, 1 pipeline'). Use a proof scene only if a proof image "
                  "of our own screen is supplied. Plain first person: 'Humne banaya, ye mila'."),
    },
    "quote_card": {
        "label": "ONE LINE", "accent": "#ffc83d", "scenes": (2, 4), "research": False,
        "guide": ("One memorable line in the house voice with one number or one rule behind it. 2 to 4 scenes: the line as the hook, "
                  "one supporting fact, closing."),
    },
}

# From the research doc's first two weeks plan. Monday = 0.
WEEK_PLAN = {0: "hidden_rule", 1: "build_in_public", 2: "scam_alert", 3: "ra_explains",
             4: "quote_card", 5: "hidden_rule", 6: "news_24h"}


def pick_format(today: dt.date | None = None, has_news_source: bool = False) -> str:
    if has_news_source:
        return "news_24h"  # news-jack within 24 hours
    return WEEK_PLAN[(today or dt.date.today()).weekday()]
