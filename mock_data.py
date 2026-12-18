"""Canned answers so the whole pipeline can be tested offline: python run_daily.py --mock"""
from __future__ import annotations
import json
import re

CANDIDATES = [
    {"index": 0, "title": "RBI keeps repo rate unchanged, says inflation under watch", "source": "RBI",
     "published": "2026-12-12T09:00:00+00:00", "link": "", "kind": "news",
     "summary": "The central bank kept the policy repo rate unchanged."},
    {"index": 1, "title": "Sensex, Nifty end higher as banking stocks gain", "source": "Example News",
     "published": "2026-12-12T11:00:00+00:00", "link": "", "kind": "news", "summary": ""},
    {"index": 2, "title": "SIP inflows", "source": "Google Trends India",
     "published": "2026-12-13T02:00:00+00:00", "link": "", "kind": "trend", "summary": "approx searches: 20,000+"},
]

PICKS = {"picks": [
    {"type": "teaching", "topic": "Support और Resistance", "angle": "फ़र्श और छत का उदाहरण", "why": "series"},
    {"type": "news", "topic": "RBI ने रेपो रेट नहीं बदला", "source_index": 0, "angle": "आपकी EMI पर असर", "why": "big news"},
    {"type": "trending", "topic": "SIP क्या है", "source_index": 2, "angle": "सबसे आसान भाषा में", "why": "trending"},
]}


def _script(kw: str) -> dict:
    return {"title": "एक राज़ चार्ट का", "scenes": [
        {"kind": "hook", "title": "क्या आप **यह** जानते हैं?", "items": [], "mood": "excited",
         "notification": {"title": "Chart का राज़", "sub": "आज का सबक तैयार है"},
         "narration": "[excited] क्या आप जानते हैं, बाज़ार में एक छुपा हुआ फ़र्श और छत होती है?"},
        {"kind": "points", "title": "आज का सबक", "items": ["पहली बात", "दूसरी बात", "तीसरी बात"], "mood": "happy",
         "narration": "[cheerful] आज हम तीन आसान बातें सीखेंगे, एक के बाद एक, बिल्कुल सरल भाषा में।"},
        {"kind": "points", "title": "चार्ट पर देखिए", "items": ["तीन बार वापसी"],
         "chart": {"candles": [[100, 104, 98, 102], [102, 103, 92, 94], [94, 99, 90, 98], [98, 108, 97, 106],
                               [106, 110, 100, 101], [101, 102, 90, 93], [93, 100, 90, 99], [99, 111, 98, 109]],
                   "levels": [{"value": 90, "label": "Support", "tone": "green"},
                              {"value": 110, "label": "Resistance", "tone": "red"}],
                   "notes": [{"index": 2, "text": "bounce", "tone": "yellow"}], "highlight": [6],
                   "volume": [5, 7, 9, 6, 8, 10, 9, 12]},
         "narration": "[calm] देखिए, कीमत तीन बार नब्बे के पास से वापस लौट आई, और एक सौ दस पर अटक गई।"},
        {"kind": "points", "title": "हर Candle बताती है", "items": [], "anatomy": {"tone": "green"},
         "narration": "[calm] हर कैंडल चार बातें बताती है, ऊँचा, खुला, बंद और नीचा भाव।"},
        {"kind": "points", "title": "उदाहरण", "items": [],
         "table": {"head": ["Open", "High", "Low", "Close"], "rows": [["100", "110", "95", "108"]]},
         "compare": {"left": {"title": "Support", "items": ["फ़र्श", "खरीदार आते हैं"], "tone": "green"},
                     "right": {"title": "Resistance", "items": ["छत", "बेचने वाले आते हैं"], "tone": "red"}},
         "narration": "[serious] फ़र्श पर खरीदार आते हैं, और छत पर बेचने वाले।"},
        {"kind": "flow", "title": "तीन कदम", "items": ["चार्ट खोलिए", "लेवल ढूँढिए", "ज़ोन समझिए"],
         "narration": "[calm] पहले चार्ट खोलिए, फिर लेवल ढूँढिए, और आख़िर में उसे ज़ोन की तरह समझिए।"},
        {"kind": "warning", "title": "ध्यान रखें", "items": ["एक संकेत काफ़ी नहीं", "सीखते रहिए"], "mood": "worried",
         "caption": "पहले सीखिए", "caption_tone": "green",
         "narration": "[serious] लेकिन याद रखिए, सिर्फ़ एक संकेत देखकर कभी कोई फ़ैसला मत लीजिए।"},
        {"kind": "cta", "title": "और सीखना है?", "items": ["उस दोस्त को, जिसे चार्ट समझना है"], "mood": "happy",
         "narration": f"[cheerful] और सीखना है? कमेंट करें {kw}, फ़ॉलो करें और बेल दबाना न भूलें!"},
    ], "caption": "एक छुपा राज़ जो हर नए निवेशक को जानना चाहिए। और सीखने के लिए कमेंट करें।",
        "hashtags": ["#sharemarket", "#finance"], "facts_to_verify": ["mock data: nothing to verify"]}


def _reel_script() -> dict:
    return {"format": "hidden_rule", "hook_number": "0", "title": "Locker ka hidden rule", "scenes": [
        {"kind": "hook", "title": "Locker mein chori? Bank dega **0** rupaye", "items": [],
         "notification": {"title": "Locker alert", "sub": "RBI circular padho"},
         "narration": "Maine RBI ka circular padha. Locker mein chori ho jaye, toh bank ki zimmedari bahut limited hoti hai."},
        {"kind": "points", "title": "Bank ki zimmedari", "items": ["Limit hoti hai", "Saal ka kiraya x 100"], "mood": "worried",
         "narration": "Agar bank ki galti sabit ho, toh bhi usse zyada se zyada saal ke kiraye ka sau guna milta hai."},
        {"kind": "points", "title": "Locker vs insurance", "items": [],
         "compare": {"left": {"title": "Locker", "items": ["Safe rakhta hai", "Insurance nahi"], "tone": "red"},
                     "right": {"title": "Ghar ka bima", "items": ["Saman cover hota hai"], "tone": "green"}},
         "narration": "Matlab locker sirf jagah deta hai. Andar rakhe saman ka insurance alag se dekhna padta hai."},
        {"kind": "steps", "title": "Aaj ye check karo", "items": ["Locker agreement padho", "Insurance policy dekho"],
         "narration": "Aaj apna locker agreement padho, aur dekho ki tumhari policy mein ye saman aata hai ya nahi."},
        {"kind": "cta", "title": "Kal ek aur hidden rule", "items": [], "mood": "happy",
         "narration": "Kal ek aur hidden rule bataunga. Follow kar lo, taaki miss na ho."}],
        "closing_line": "Kal ek aur hidden rule bataunga. Follow kar lo, taaki miss na ho.",
        "facts_to_verify": ["mock data"]}


def answer(prompt: str) -> str:
    if "TASK:reel_script" in prompt or "TASK:structure_script" in prompt:
        return json.dumps(_reel_script(), ensure_ascii=False)
    if "TASK:compliance_review" in prompt:
        return json.dumps({"verdict": "pass", "reasons": []})
    if "TASK:reel_caption" in prompt:
        return json.dumps({"caption": "Locker mein chori? Bank dega 0 rupaye. RBI circular padho.\nSource: RBI circular (mock)",
                           "hashtags": ["#bankinglocker", "#rbi", "#moneyrules", "#mysamriddhi", "#financeeducation"]})
    if "TASK:select_topics" in prompt:
        return json.dumps(PICKS, ensure_ascii=False)
    if "TASK:write_script" in prompt:
        m = re.search(r'comment "([^"]+)"', prompt)
        return json.dumps(_script(m.group(1) if m else "सौ"), ensure_ascii=False)
    if "TASK:review_video" in prompt:
        return json.dumps({"verdict": "pass", "issues": [
            {"severity": "low", "where": "mock", "problem": "mock review only", "fix": "none"}]})
    return "{}"
