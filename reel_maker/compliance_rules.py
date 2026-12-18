"""Rule-based scanner. Can only block; a model's opinion can never turn a block into a pass."""
from __future__ import annotations
import os
import re

import compliance as base  # existing MySamriddhi rules: advice, return claims, named-stock calls
from .templates import REQUIRED_DISCLAIMER

EXTRA = {
    "tip": [r"\btips?\b", r"\bhot\s+tip\b"],
    "buy_sell_call": [
        r"\b(?:buy|sell|hold|accumulate)\s+(?:karo|kar\s*lo|kar\s*do|now|today|this|these|it|ise|isko)\b",
        r"\b(?:kharid|khareed|bech|becho)\w*\s*(?:lo|do|lijiye|karo)\b",
        r"\b(?:le|lele|le\s*lo)\s+(?:ise|isko|ye)\s+(?:abhi|aaj)\b",
        r"\bpaisa\s+(?:daalo|dalo|lagao)\b",
    ],
    "price_target": [r"\btarget\s*(?:price|of|hai|is|:)?\s*(?:₹|rs\.?)?\s*\d", r"टारगेट\s*(?:प्राइस|₹)?\s*\d"],
    "return_or_pnl_figure": [
        r"\d[\d,.]*\s*%\s*(?:returns?|profit|munafa|munafe|gain|retun)\b",
        r"(?:₹|rs\.?)\s*[\d,.]+\s*(?:k|lakh|lakhs|crore|cr)?\s*(?:ka\s+|ke\s+)?(?:profit|loss|munafa|nuksan)\b",
        r"\bp\s*&\s*l\b", r"\bprofit\s+of\b",
    ],
    "guarantee": [r"\bpakka\s+(?:return|munafa|profit|paisa)", r"\bpaisa\s+(?:double|dugna|doguna)\b",
                  r"\b(?:double|triple)\s+ho\s+jayega\b", r"\bbilkul\s+safe\b"],
}
RESEARCH = [r"\bresearch\b", r"\brating\b", r"\bour\s+analysis\b", r"\bresearch\s+report\b", r"रिसर्च"]


def _texts(script: dict) -> list[tuple[str, str]]:
    out = [("title", script.get("title", "")), ("caption", script.get("caption", "")),
           ("closing_line", script.get("closing_line", ""))]
    for i, sc in enumerate(script.get("scenes", [])):
        out += [(f"scene{i+1}.title", sc.get("title", "")), (f"scene{i+1}.narration", sc.get("narration", ""))]
        out += [(f"scene{i+1}.item{j+1}", it) for j, it in enumerate(sc.get("items", []))]
        out.append((f"scene{i+1}.caption", sc.get("caption", "")))
        for key in ("notification", "calendar", "big"):
            out += [(f"scene{i+1}.{key}.{k}", str(v)) for k, v in (sc.get(key) or {}).items()]
    return out


def ra_line() -> str:
    return os.environ.get("RA_REG_LINE", "").strip()


def scan(script: dict, check_disclaimer: bool = True, need_ra: bool | None = None) -> list[dict]:
    issues = list(base.scan(script))
    for where, text in _texts(script):
        for rule, pats in EXTRA.items():
            for p in pats:
                m = re.search(p, text or "", flags=re.IGNORECASE)
                if m:
                    issues.append({"where": where, "rule": rule, "match": m.group(0)})
    if check_disclaimer and (script.get("disclaimer") or "").strip() != REQUIRED_DISCLAIMER:
        issues.append({"where": "disclaimer", "rule": "missing_disclaimer",
                       "match": f"must be exactly: {REQUIRED_DISCLAIMER}"})
    all_text = " ".join(t for _, t in _texts(script))
    research = any(re.search(p, all_text, flags=re.IGNORECASE) for p in RESEARCH) or script.get("format") == "ra_explains"
    if need_ra is not None:
        research = research or need_ra
    if research:
        line = script.get("ra_line") or ""
        if not ra_line():
            issues.append({"where": "ra_line", "rule": "research_without_ra_line",
                           "match": "research claim but RA_REG_LINE is not configured"})
        elif line != ra_line():
            issues.append({"where": "ra_line", "rule": "research_without_ra_line",
                           "match": "research claim without the RA registration line"})
    return issues
