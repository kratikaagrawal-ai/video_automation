"""Rule-based safety scan. A model's opinion can block a video; only this code can pass it.

Same posture as the MyYukti engine: education only, never advice or return promises.
"""
from __future__ import annotations
import re

PATTERNS = {
    "advice": [
        r"\b(?:i|we)\s+(?:recommend|suggest|advise)\b",
        r"\byou\s+should\s+(?:buy|sell|invest\s+in|exit|book\s+profits?)\b",
        r"\b(?:buy|sell)\s+(?:this|these)\s+(?:stock|share|fund)s?\b",
        r"\btarget\s+price\b",
        r"\bsure[-\s]?shot\b",
        r"खरीद\s*लो",
        r"बेच\s*दो",
        r"ज़रूर\s*खरीदें",
        r"टिप",
    ],
    "return_claim": [
        r"\bguarantee[d]?\b",
        r"\bassured\s+(?:return|profit)s?\b",
        r"\brisk[-\s]?free\b",
        r"\bwill\s+(?:double|triple)\b",
        r"गारंटी",
        r"पक्का\s*(?:मुनाफ़ा|मुनाफा|रिटर्न)",
        r"दोगुना\s*(?:हो\s*जाएगा|होगा)",
        r"(?:रातों-रात|रातोंरात)\s*अमीर",
    ],
    "named_action": [
        r"\b[A-Z]{3,12}\b(?=\s*(?:at|above|below|target)\b)",
    ],
}


def _texts(script: dict) -> list[tuple[str, str]]:
    out = [("title", script.get("title", "")), ("caption", script.get("caption", ""))]
    for i, sc in enumerate(script.get("scenes", [])):
        out.append((f"scene{i+1}.title", sc.get("title", "")))
        out.append((f"scene{i+1}.narration", sc.get("narration", "")))
        for j, it in enumerate(sc.get("items", [])):
            out.append((f"scene{i+1}.item{j+1}", it))
        out.append((f"scene{i+1}.caption", sc.get("caption", "")))
        for key in ("notification", "calendar", "big"):
            for sub, val in (sc.get(key) or {}).items():
                out.append((f"scene{i+1}.{key}.{sub}", str(val)))
    return out


def scan(script: dict) -> list[dict]:
    issues = []
    for where, text in _texts(script):
        for rule, pats in PATTERNS.items():
            for p in pats:
                m = re.search(p, text or "", flags=re.IGNORECASE)
                if m:
                    issues.append({"where": where, "rule": rule, "match": m.group(0)})
    return issues


def _hit(text: str) -> bool:
    for pats in PATTERNS.values():
        for p in pats:
            if re.search(p, text or "", flags=re.IGNORECASE):
                return True
    return False


def scrub(script: dict) -> dict:
    """Last resort, in code: remove every sentence, item or caption line that trips a rule, so nothing unsafe can be published."""
    safe_line = "ध्यान रखिए, यह सिर्फ़ सीखने के लिए है।"
    for sc in script.get("scenes", []):
        parts = re.split(r"(?<=[।.?!])\s+", sc.get("narration", ""))
        kept = [x for x in parts if not _hit(x)]
        tag = re.match(r"\[[^\]]*\]", sc.get("narration", ""))
        body = " ".join(kept).strip()
        if not re.sub(r"\[[^\]]*\]", "", body).strip():
            body = (tag.group(0) + " " if tag else "") + safe_line
        sc["narration"] = body
        sc["items"] = [i for i in sc.get("items", []) if not _hit(i)]
        if _hit(sc.get("title", "")):
            sc["title"] = "ध्यान रखिए"
        if _hit(sc.get("caption", "")):
            sc.pop("caption", None)
        for key in ("notification", "calendar", "big"):
            if sc.get(key) and any(_hit(str(v)) for v in sc[key].values()):
                sc.pop(key, None)
    if _hit(script.get("title", "")):
        script["title"] = script.get("topic", "")
    if _hit(script.get("caption", "")):
        script["caption"] = script.get("topic", "") + " | " + safe_line
    return script
