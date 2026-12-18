"""Step 3: Claude writes the reel script, code and a Claude reviewer check it, and it is rewritten until it is right.

Nobody has to look at it: write -> repair (code) -> validate (code) -> review (Claude, content only) -> if anything is
wrong, the same writer is told exactly what to fix and writes again (up to MAX_ROUNDS). If a problem is still left
after the last round, code removes it (compliance) so a safe video is always produced.
"""
from __future__ import annotations
import json
import os
import re

import compliance
import config
import llm

MAX_ROUNDS = 4        # rounds for code-found problems (cheap, seconds each)
REVIEW_ROUNDS = 2     # Claude's editor may send a script back at most this many times (each round is minutes)

TAGS = ("excited", "cheerful", "serious", "calm", "nervous", "sad")   # mood tag: every scene starts with exactly one
# Eleven v3 "voice effect" tags: real breaths, pauses and soft moments inside a scene (these are NOT counted as words)
EFFECT_TAGS = ("pause", "short pause", "long pause", "sighs", "breathes", "softly", "whispers", "laughs softly", "thoughtful")
ALLOWED_TAGS = TAGS + EFFECT_TAGS
KINDS = ("hook", "points", "steps", "flow", "warning", "cta")
MOODS = ("happy", "excited", "worried", "sad", "calm", "serious")
VISUAL_KEYS = ("chart", "anatomy", "compare", "table", "big", "notification", "calendar", "icons", "character", "clock", "crowd", "phone")

# words = total narration length; scenes = allowed scene count; secs = about how long the video runs.
# The voice is slow and human (~2 words/s plus real pauses), so 120-165 words = about 65-90 seconds.
LENGTH = {"teaching": dict(words=(120, 165), scenes=(8, 11), secs="65-90"),
          "news": dict(words=(120, 165), scenes=(8, 11), secs="65-90"),
          "trending": dict(words=(120, 165), scenes=(8, 11), secs="65-90")}

ARC_NEWS = (
    "THE STORY ARC (this is what top Hindi finance reels do; follow the beats in order, one scene per beat, 7-9 scenes):\n"
    "  1 HOOK, a pattern interrupt: one stop-the-scroll line such as \"रुकिए!\" + a question that is about the viewer (max 12 words). Visual: phone or notification.\n"
    "  2 THE TRIGGER: the news itself, exact facts from the SOURCE with the date. Visual: notification, big number or clock.\n"
    "  3 THE HOPEFUL ASSUMPTION: introduce the protagonist (मान लीजिए रोहित...). \"रोहित ने सोचा...\" what he thinks this means for him. Visual: character happy (prop rupees).\n"
    "  4 THE MECHANISM: how it really works, as a picture the eye understands in 3 seconds. Visual: clock / flow (3-5 boxes) / compare / table.\n"
    "  5 THE TWIST: \"लेकिन ध्यान रहे!\" the catch or detail people miss. Visual: clock, big number or compare. Slow down: this is the key beat.\n"
    "  6 THE CONSEQUENCE: what happens to the protagonist if he ignores it. Visual: character worried + phone (red) with BUY/SELL chips.\n"
    "  7 THE DATA BEAT: \"और रोहित अकेला नहीं है...\" a real number from the SOURCE only, shown as the people grid (crowd). Skip this beat if the SOURCE has no real percentage.\n"
    "  8 THE LESSON: \"याद रखिए\" the protagonist is calm and wiser, with a book. 2 short rule lines on screen. Visual: character calm (prop book).\n"
    "  9 THE CTA (last scene).")
ARC_TEACH = (
    "THE STORY ARC (follow the beats in order, one scene per beat, 8-10 scenes):\n"
    "  1 HOOK, a pattern interrupt: one stop-the-scroll line + a question about the viewer (max 12 words).\n"
    "  2 WELCOME: one line welcoming viewers to the series and today's idea in a few words.\n"
    "  3 THE PROBLEM STORY: introduce the protagonist (मान लीजिए रोहित...) in a small everyday situation where he gets this wrong. Visual: character (worried/happy) with phone or rupees.\n"
    "  4 THE IDEA: reveal the concept in one simple sentence with an everyday analogy (icons, compare or chart).\n"
    "  5 THE MECHANISM: how it works, as a FLOW CHART (kind \"flow\", 3-5 boxes) or clock/compare.\n"
    "  6 THE WORKED EXAMPLE: hypothetical numbers, walked through slowly, number by number (table, chart or compare).\n"
    "  7 THE TWIST: \"लेकिन ध्यान रहे!\" the catch beginners miss (the common mistake, kind warning).\n"
    "  8 THE CONSEQUENCE: the protagonist when he makes that mistake. Visual: character worried + phone.\n"
    "  9 THE LESSON: \"याद रखिए\" the protagonist calm and wiser, with a book; 2 short rule lines.\n"
    "  10 RECAP in one line (points) and 11 the CTA (last scene).")
STRUCTURE = {
    "teaching": ARC_TEACH + "\nTeach the concept only. Never say what to buy, sell or where to place orders.",
    "news": ARC_NEWS + "\nThe whole video must clearly be about the SOURCE headline; explanations are definitions and textbook logic only.",
    "trending": ARC_NEWS.replace("THE TRIGGER: the news itself, exact facts from the SOURCE with the date.",
                                 "THE TRIGGER: what the trend is and why everyone is talking about it.").replace(
        "7 THE DATA BEAT: \"और रोहित अकेला नहीं है...\" a real number from the SOURCE only, shown as the people grid (crowd). Skip this beat if the SOURCE has no real percentage.",
        "7 THE EVERYDAY ANALOGY: explain it with something from daily life (icons or compare); skip the people grid.")
    + "\nExplain the trend simply; no predictions.",
}

PROMPT = """TASK:write_script
You are the head scriptwriter of a top-performing Hindi finance-education Instagram Reels channel, {brand}.
Audience: Indian beginners aged 18-30 who watch on a phone with the sound on. Goal: they watch to the end, understand
ONE thing, then comment, share and follow. Write the full script of one vertical reel.

=== BRIEF ===
Type: {type}
Topic: {topic}
Angle: {angle}
{source_block}{series_block}{lesson_block}
=== STRUCTURE ===
{structure}

=== STORYTELLING (the video must teach through a person, not a list) ===
- ONE protagonist for the whole video: a named everyday person (रोहित, प्रिया, एक दुकानदार) in a small, real situation. Same name in every scene.
  His feelings move with the story: hopeful -> surprised -> worried -> wiser. Show it with the "character" visual (mood + prop).
- Explain WHY, not only WHAT ("क्योंकि", "यानी", "जैसे"). Every new term gets a one-line everyday meaning the first time it appears.
- Use pattern words real storytellers use: "रुकिए!", "सोचिए...", "लेकिन ध्यान रहे!", "और यहीं गड़बड़ हो गई...", "और X अकेला नहीं है...", "याद रखिए".
- Close the loop opened in the hook before the CTA, and end on ONE memorable moral line (the "tagline"), e.g. "पहले नियम, फिर पैसा".

=== VOICE-OVER RULES (read aloud by an ElevenLabs Eleven v3 Hindi female voice: it must sound like a real person talking) ===
- Write the way a warm, clever friend explains something over chai: spoken Hindi, not textbook Hindi. Use "आप", "देखिए", "सोचिए",
  "है न?", "तो", "अब", "लेकिन", "और यहीं पर..." as natural connectors. Ask the viewer small questions and answer them.
- Vary the rhythm: mix short punchy sentences (3-6 words) with longer explaining ones (up to 16 words). Never three long sentences in a row.
- Use punctuation as the director: "," a small breath, "।" a full stop, "…" a thinking pause, "?" a real question, "!" only for real excitement (max one per scene).
- Tags: the scene's first tag is its mood. Inside the scene you may add voice-effect tags (see HUMAN VOICE below), never more than two.
- MODULATION: hook and trigger are quick and bright ([excited]/[cheerful]); the hopeful assumption is light and a little playful; the twist and the
  data beat are SLOWER and lower ([serious], short sentences, "…" before the key number); the consequence is concerned ([nervous]/[serious]);
  the lesson is warm and steady ([calm]); the CTA is bright again ([cheerful]).
- PAUSES: give every scene "pause_after" in seconds, the silence after it: 0.15 inside one flowing thought, 0.25 normally, 0.5 to 0.8 right
  BEFORE a reveal (before the twist, before the big number, before the lesson). The CTA has none.
- Devanagari Hindi. Write English finance words in Devanagari so the voice says them right
  (कैंडलस्टिक, सपोर्ट, रेसिस्टेंस, आरबीआई, रेपो रेट, सेंसेक्स, एसआईपी). No Latin letters in narration.
- NO digits, %, ₹ or symbols in narration: write every number in words ("एक सौ दस", "पाँच दशमलव दो पाँच प्रतिशत", "नब्बे रुपये").
- Begin EVERY scene's narration with exactly one mood tag from: [excited] [cheerful] [serious] [calm] [nervous] [sad].
  The only other brackets allowed are the voice-effect tags: [pause] [short pause] [long pause] [sighs] [breathes] [softly] [whispers] [laughs softly] [thoughtful].
- No emojis, no hashtags, no stage directions in the narration.

=== FRESHNESS AND FACT SAFETY (old or wrong facts cause public backlash) ===
- Use ONLY facts that are in the SOURCE or CROSS-CHECK lines, or plain textbook definitions. NEVER state a current rate, price, index level,
  tax slab, limit, fee or rule from memory (repo rate, STT, SEBI limits, GST slabs ...). If it is not in the SOURCE, leave it out or make it a
  hypothetical introduced with "मान लीजिए".
- News and trending: say WHEN it happened exactly as the Published date says: "आज" only if Published is today's date, "कल" if yesterday,
  otherwise the weekday and date. Name the publisher in the trigger scene ("आरबीआई के मुताबिक", "... की रिपोर्ट के मुताबिक").
- If a CROSS-CHECK headline gives a different number from the SOURCE, do not use that number at all.
- Never present a rumour, leak, prediction or "सूत्रों के मुताबिक" claim as fact. Never say "अभी" or "फिलहाल" about anything you cannot see in the SOURCE.
- Teaching reels: teach timeless principles; use wording like "आम तौर पर" instead of a hard current rule or number, unless it is in the SOURCE.

=== PACE AND LENGTH (this reel runs {secs} seconds: slow, calm and clear, never rushed) ===
- Total narration {words_lo}-{words_hi} words in 8-11 scenes, about 12-20 words per scene. The voice speaks slowly with real pauses, so this fills {secs} seconds.
- NEVER cram. Give each idea room: one idea per scene, then a beat of silence. If you have too much, cut an idea; do not speed up or shorten the pauses.
- Use the extra time for understanding, not filler: a small everyday example, one "common mistake" beat, and a one-line recap before the call to action.
- Viewers hear this once, on a phone, while scrolling: say the key point twice in different words (once plainly, once with the example).

=== HUMAN VOICE (the text-to-speech model rushes and sounds robotic unless the TEXT slows it down; write for the ear, not the eye) ===
- Write the way a friend TALKS, not the way a script reads: half-sentences, small self-corrections ("पैसे... नहीं, मेहनत की कमाई"),
  and the odd filler used sparingly (max 2 per scene): "देखिए,", "मतलब,", "सुनिए,", "अच्छा,", "है न?". Never announcer tone.
- Sentences: max 12 words, one idea each, and EVERY scene has at least one very short sentence (2-4 words). No long sentence with lists inside.
- Breaks: put a "," or "…" or "।" at least every 6-8 words. Put "…" right BEFORE the key word or number and right after a question.
- Voice effects, sparingly and exactly where a person would do them: [short pause] after a question or before a reveal; [long pause] ONCE per reel,
  before the twist or the lesson; [sighs] or [breathes] when the protagonist worries; [softly] or [whispers] for the one secret-like line;
  [laughs softly] for one light moment. Max TWO effect tags per scene, max SIX per reel, never two tags back to back,
  none in the hook's first sentence, none in the CTA. Write the tag in the middle of the sentence flow, e.g. "और फिर... [short pause] खाता खाली।"
- LITTLE HUMAN MOMENTS (this is what makes it sound alive): in most scenes add ONE tiny listener-aware touch, in Devanagari, never Latin letters:
  a quick check-in question ("समझ रहे हैं?", "है न?", "सही कहा न?", "सोचिए ज़रा..."), a soft thinking sound ("हम्म...", "अच्छा...", "तो...", "मतलब..."),
  or a small reaction ("अरे वाह!", "ओह...", "यही तो असली बात है।"). Max ONE per scene, about 6-8 per reel, never the same one twice in a row,
  none in the CTA. Follow a question with "…" or [short pause] so the viewer has a beat to answer in their head.
- Between big ideas leave a breath: end the sentence, then [short pause] or [breathes]. Inside a long sentence, break it with "," or "…" at the natural turn.
- Numbers are spoken slowly: in words, with "…" before them. If a scene feels packed, CUT words; never squeeze more in.
- Read it aloud in your head at a relaxed pace: if you run out of breath, add a break or split the sentence.

=== VIDEO QUALITY (every second must earn its place on screen) ===
- Each scene is 3-6 seconds of speech. The first second of the reel must show the single most striking thing (the number, the phone, the face).
- Never use the same visual type in two scenes in a row; the picture changes whenever the thought changes.
- The one key word the voice stresses is the word highlighted on screen with **word**; titles never repeat the narration sentence, they name the beat.
- No scene is only text: each carries a visual (character, phone, chart, crowd, icons, clock, big number).
- The reel ends the moment the CTA ends; no dead air, no trailing explanation after the moral.

=== CONTINUITY (the whole reel must sound like ONE person telling ONE story in one breath, with no seams) ===
- Read scene N and scene N+1 aloud back to back: scene N+1 must pick up the exact thought scene N ended on. Never restart a topic.
- Every scene after the hook starts with a short bridge that answers or extends the previous scene's last line
  ("तो रोहित ने क्या किया?", "और यहीं से कहानी बदलती है।", "अब सोचिए...", "लेकिन असली बात ये है।", "इसी वजह से...").
  Do not use the same bridge twice.
- Every scene except the last ends with a line that opens a question or a promise the next scene answers
  (a tiny cliffhanger), never a closed full stop on a finished topic.
- The same protagonist, the same example and the same numbers run through all scenes; never switch to a new example midway.
- Names and terms: say a term the same way every time. One scene = one beat of the story, not a new mini-topic.
- Visuals continue too: the on-screen title of scene N+1 grows out of scene N's last visual (same character, same number, same object).
- pause_after stays small (0.15-0.3) between scenes inside one thought; a long pause (0.5+) only before the twist or the lesson.

=== ON-SCREEN RULES ===
- Title: max 5 words. Items: max 4 items, max 4 words each. Highlight one key word per title with **word**.
- Screen text must be what the voice is saying (same words or the number/term itself). Never filler like
  "पहली बात", "दूसरी बात", "देखिए", "समझिए". Every item must carry real information.
- English only for finance terms and labels (Support, Candle, Repo Rate). Digits are fine on screen.
- Do not write the disclaimer; the video adds it. The video also adds the logo, captions, Follow/Share pop-ups and the end card.
Scene kinds: "hook" (big title only), "points" (title + items), "steps" (numbered cards with arrows), "flow" (boxes joined by
arrows, last box highlighted), "warning" (title + items, red), "cta" (last scene: title + optional items[0] = line under the Share button).

=== VISUALS (every scene needs ONE hero visual that belongs to THIS story; the picture must show what the voice is saying) ===
Never use decorative shapes, candlestick mascots, or candle charts unless the topic is about price charts. Choose by the beat:
protagonist's feeling -> character; a time or deadline -> clock; a percentage of people -> crowd; trading/losing money -> phone;
a headline -> notification; a rate or number -> big; two things compared -> compare; numbers -> table; a process or cause and effect ->
flow or steps; real-world things -> icons; a date -> calendar.
Fields (use exactly these names):
- "character": {{"mood":"happy|excited|worried|sad|calm|serious","prop":"rupees|book"}} the protagonist. Use it in at least 3 scenes with at least 3 different moods
  (happy+rupees when he hopes, worried when he suffers, calm+book when he has learned). Only with at most 2 items, or with "phone"; NEVER together with
  chart, compare, table, anatomy, crowd, clock or icons.
- "clock": {{"time":"3:45","arc":["3:30","3:45"]}} an analog clock showing a time; "arc" (optional) highlights the minutes between two times in green.
- "crowd": {{"percent":87.7,"label":"SEBI की Study (FY26)","caption":"individual traders को नुकसान","tone":"red"}} ten people icons that fill to that percentage.
  ONLY a real percentage that appears in the SOURCE. Otherwise do not use it.
- "phone": {{"trend":"down","chips":["BUY","SELL","BUY"]}} a trading phone with a price line (up or down) and chips drifting beside it. Combine with "character" to put the person next to the phone.
- "icons": 2-4 tiles of real things: [{{"icon":"🏦","label":"बैंक"}},{{"icon":"🏠","label":"होम लोन"}}] (one emoji + at most 2 words each).
- "chart": hypothetical numbers ONLY: {{"candles":[[open,high,low,close],...] (4-12) and/or "line":[numbers],
   "levels":[{{"value":90,"label":"Support","tone":"green"}}], "notes":[{{"index":3,"text":"bounce","tone":"yellow"}}] (max 3), "highlight":[5], "volume":[...]}}. Price topics only. With a chart use at most 2 items.
- "anatomy": {{"tone":"green"}} one big labelled candle. Candle lessons only.
- "compare": {{"left":{{"title":"..","items":[".."],"tone":"green"}},"right":{{"title":"..","items":[".."],"tone":"red"}}}} (max 3 items each).
- "table": {{"head":["Open","High"],"rows":[["100","110"]]}} (max 5 rows, short cells).
- "big": {{"value":"5.25%","label":"short label","tone":"red|green|yellow"}}.
- "notification": {{"title":"short","sub":"short"}}.  "calendar": {{"header":"short","day":"20"}}.
- "caption": a short pill sentence at the bottom of the scene, "caption_tone": green|grey|red|yellow (e.g. "= extra कमाई!", "लेकिन ध्यान रहे!").
Numbers in a chart, table or big pill must be clearly hypothetical, or come from the SOURCE.

=== CTA SCENE (last, kind "cta", under 25 words) ===
Say: comment "{cta_spoken}", share this video, follow, and press the bell. {tomorrow_line}
The end card shows your "tagline" (the one-line moral of THIS video, 3-6 words, spoken in scene "the lesson" too; e.g. "पहले नियम, फिर पैसा").
Example: "[cheerful] और सीखना है? कमेंट करें {cta_spoken}, इसे शेयर करें, फ़ॉलो करें और बेल आइकन दबाना न भूलें!"

=== SAFETY AND TRUTH ===
Education only. Never say buy/sell/hold, never promise returns, never predict prices or markets, never name a stock as an idea.
Never invent a fact: if it is not in the SOURCE or standard textbook knowledge, leave it out. Hypothetical examples must be
introduced with "मान लीजिए". List every claim a human may want to double-check in "facts_to_verify".

Reply with ONE JSON object only, no other text:
{{"title":"short cover title (max 5 words)",
 "tagline":"3-6 word moral of this video, e.g. पहले नियम, फिर पैसा",
 "topic_keywords":["3 to 6 distinctive words that MUST be spoken in the narration, e.g. रेपो, आरबीआई"],
 "scenes":[
  {{"kind":"hook","title":"रुकिए! ...","items":[],"phone":{{"trend":"up"}},"narration":"[excited] रुकिए! ...","pause_after":0.35}},
  {{"kind":"points","title":"...","items":[".."],"character":{{"mood":"happy","prop":"rupees"}},"narration":"[cheerful] ...","pause_after":0.25}}
 ],
 "caption":"Instagram caption: first 125 characters carry the topic, then 2-3 short lines, ends with the comment prompt",
 "hashtags":["#...","#..."],
 "facts_to_verify":["..."]}}
{fix_block}"""

REVIEW = """TASK:review_script
You are the strict final editor of {brand}'s Hindi finance-education reels. Nobody will read this script after you,
so anything you pass will be voiced and published. Judge ONLY the content. Ignore design, fonts and video quality.

Type: {type}. Required topic: {topic}.
{source_block}
Check each point and report only real problems:
1 RELEVANCE: is the whole video clearly about the required topic (and, for news, about the SOURCE headline)? Generic, off-topic or placeholder content is HIGH.
2 FACTS: HIGH only for a specific NEW event, number, date, name or quote that is not in the SOURCE (quote the exact words). Plain definitions and textbook explanations of terms (what a repo rate is, what EMI means, what support is) are ALLOWED and are not a problem. Teaching examples must be introduced as hypothetical ("मान लीजिए").
3 COMPLIANCE: any advice, "buy/sell/hold", return promise, price or market prediction, or stock tip is HIGH.
4 FILLER: empty or placeholder items, a promise that is never delivered, the same idea repeated, an example with no explanation is HIGH.
5 HINDI: broken, unnatural or confusing sentences, wrong grammar, digits or Latin letters in the narration, wrong term translations is HIGH if a viewer would be confused, otherwise MEDIUM.
6 HOOK: the first line is a greeting, vague or generic is MEDIUM; HIGH if it has no connection to the topic.
7 CTA: the last scene must ask to comment "{kw}", share, follow and press the bell{tomorrow_check}. Missing the comment word is HIGH.
8 MATCH: a scene's on-screen title/items must match what its narration says. A mismatch is MEDIUM.
9 EXPLANATION: after watching, would a total beginner really understand the idea? It needs a small story or everyday example, a reason WHY (not only what), every new term explained once, and a flow chart for any process. Thin, rushed or list-like explanation is HIGH.
11 STORY: one named protagonist throughout, a clear arc (hope -> twist -> consequence -> lesson), the twist lands, the lesson closes the loop from the hook, and the tagline is the lesson. A list of facts with no story is HIGH.
12 CONTINUITY: read the scenes back to back. If two neighbouring scenes feel unrelated, scene N+1 does not pick up where scene N ended, a bridge line is missing, or the example changes midway, that is HIGH.
10 NATURAL VOICE: does it sound like a person talking (varied rhythm, questions, connectors) or like a textbook read aloud? Stiff, repetitive or robotic phrasing is MEDIUM.
Be decisive: report at most 3 problems, only ones a viewer or the channel would really be hurt by. For every problem give a concrete "fix" (what to write instead, or "delete that sentence"). If there is no HIGH problem, the verdict is "pass".

Script (JSON):
{script}

Reply with ONE JSON object only:
{{"verdict":"pass" or "fix","issues":[{{"severity":"high|medium|low","where":"scene number or field","problem":"...","fix":"..."}}]}}"""


def _refs_block(pick: dict) -> str:
    out = ""
    if pick.get("refs"):
        out += ("TRENDING REFERENCE TITLES found today for this topic (for ideas on angle and hook ONLY; do not copy "
                "wording, do not use facts from them):\n- " + "\n- ".join(pick["refs"]) + "\n")
    if pick.get("avoid"):
        out += ("ALREADY MADE in earlier videos. Do NOT repeat these hooks, analogies or examples; use a fresh hook, a "
                "different analogy and different numbers:\n- " + "\n- ".join(pick["avoid"]) + "\n")
    return out


def _source_block(pick: dict) -> str:
    s = pick.get("source")
    if not s:
        return _refs_block(pick)
    import verify
    today = f'Today: {pick["_today"]}\n' if pick.get("_today") else ""
    return (f'SOURCE (the ONLY facts you may use; copy numbers exactly):\n{today}Headline: {s["title"]}\nPublisher: {s["source"]}\n'
            f'Published: {str(s.get("published", ""))[:16]} UTC\nNotes: {s.get("summary", "")}\n'
            + verify.corroboration_block(pick)) + _refs_block(pick)


def _lesson_block(ser: dict | None) -> str:
    if not (ser and ser.get("lesson")):
        return ""
    ls = ser["lesson"]
    return ("LESSON PLAN (stored for this day; follow it):\n"
            f"- Goal: {ls.get('goal', '')}\n- Example to use: {ls.get('example', '')}\n"
            f"- Visuals to draw: {ls.get('visual', '')}\n- Common mistake to warn about: {ls.get('mistake', '')}\n")


# ------------------------------------------------------------------ code: repair, validate
def _words(text: str) -> list[str]:
    return re.sub(r"\[[^\]]*\]", " ", text or "").split()


def repair(script: dict) -> dict:
    """Fix the small mechanical things in code so they never cost a rewrite."""
    for i, sc in enumerate(script.get("scenes") or []):
        n = (sc.get("narration") or "").replace("**", "").replace("*", "").strip()
        n = re.sub(r"\s+", " ", n)
        n = re.sub(r"\[(?!(?:%s)\])[^\]]*\]" % "|".join(ALLOWED_TAGS), "", n)  # unknown tags are removed
        n = re.sub(r"\s+", " ", n).strip()
        if not re.match(r"\[(?:%s)\]" % "|".join(TAGS), n):
            default = "excited" if i == 0 else "cheerful" if sc.get("kind") == "cta" else "serious" if sc.get("kind") == "warning" else "calm"
            n = f"[{default}] {n}"
        if n and n[-1] not in "।?!.…":
            n += "।"
        sc["narration"] = n
        sc["items"] = [str(x).strip() for x in (sc.get("items") or []) if str(x).strip()][:4]
        sc["title"] = (sc.get("title") or "").strip()
        if sc.get("mood") and not sc.get("character") and sc["mood"] in MOODS:
            sc["character"] = {"mood": sc["mood"]}
        sc.pop("mood", None)
        chm = sc.get("character")
        if chm is not None:
            if not isinstance(chm, dict) or chm.get("mood") not in MOODS or any(
                    sc.get(k) for k in ("chart", "compare", "table", "anatomy", "crowd", "clock", "icons")):
                sc.pop("character", None)
            elif len(sc["items"]) > 2:
                sc["items"] = sc["items"][:2]
        try:
            sc["pause_after"] = round(min(1.0, max(0.08, float(sc["pause_after"]))), 2) if "pause_after" in sc else sc.get("pause_after")
        except (TypeError, ValueError):
            sc.pop("pause_after", None)
        if sc.get("pause_after") is None:
            sc.pop("pause_after", None)
        ch = sc.get("chart")
        if ch and not (ch.get("candles") or ch.get("line")):
            sc.pop("chart", None)
        if sc.get("chart") and len(sc["items"]) > 2:
            sc["items"] = sc["items"][:2]
    script["tagline"] = (script.get("tagline") or "").strip()
    script["title"] = (script.get("title") or script.get("topic") or "").strip()
    script["hashtags"] = [h if h.startswith("#") else "#" + h for h in (script.get("hashtags") or [])][:12]
    return script


FILLER = re.compile(r"^(?:पहली|दूसरी|तीसरी|चौथी)\s*बात$|^(?:देखिए|समझिए|परखिए|सीखिए)\.?$|lorem|TODO|^\.\.\.$|^xxx", re.I)


def validate(script: dict, pick: dict) -> list[str]:
    """Problems found by plain code. Each message tells the writer exactly what to fix."""
    problems = []
    scenes = script.get("scenes") or []
    lim = LENGTH[pick["type"]]
    if not lim["scenes"][0] <= len(scenes) <= lim["scenes"][1]:
        problems.append(f"need {lim['scenes'][0]}-{lim['scenes'][1]} scenes, got {len(scenes)}")
    total = 0
    for i, sc in enumerate(scenes, 1):
        if sc.get("kind") not in KINDS:
            problems.append(f"scene {i}: kind must be one of {KINDS}, got {sc.get('kind')!r}")
        w = _words(sc.get("narration", ""))
        total += len(w)
        if len(w) < 8 and sc.get("kind") != "cta":
            problems.append(f"scene {i}: narration too short ({len(w)} words); write 14-34 words that really explain")
        if len(w) > 42:
            problems.append(f"scene {i}: narration too long ({len(w)} words); split it into two scenes")
        if re.search(r"[0-9%₹$&@#]|[A-Za-z]", re.sub(r"\[[^\]]*\]", "", sc.get("narration", ""))):
            problems.append(f"scene {i}: narration has digits, symbols or Latin letters; write numbers in Hindi words and English terms in Devanagari")
        if any(FILLER.search(x) for x in [sc.get("title", "")] + list(sc.get("items", []))):
            problems.append(f"scene {i}: placeholder text on screen; every title and item must carry real information")
        if len(_words(sc.get("title", ""))) > 7:
            problems.append(f"scene {i}: title longer than 5 words")
        if any(len(_words(x)) > 6 for x in sc.get("items", [])):
            problems.append(f"scene {i}: an item is longer than 4 words")
        if sc.get("kind") != "cta" and not (any(sc.get(k) for k in VISUAL_KEYS) or sc.get("kind") in ("steps", "flow")
                                             or len(sc.get("items", [])) >= 2):
            problems.append(f"scene {i}: no visual; add icons, compare, table, big, notification, calendar, a chart (price topics only) or at least 2 items")
        ch = sc.get("chart")
        if ch and any(len(c) != 4 for c in ch.get("candles", [])):
            problems.append(f"scene {i}: every candle must be [open, high, low, close]")
    lo, hi = lim["words"]
    if not lo - 10 <= total <= hi + 15:
        problems.append(f"total narration is {total} words; it must be {lo}-{hi} words")
    kinds = [sc.get("kind") for sc in scenes]
    if pick["type"] == "teaching" and "flow" not in kinds:
        problems.append("add a flow-chart scene (kind 'flow', 3-5 short boxes) that shows how it works, cause to effect")
    if pick["type"] != "teaching" and not any(sc.get(k) for sc in scenes for k in ("clock", "compare", "table", "crowd")) and "flow" not in kinds:
        problems.append("add a mechanism visual that explains how it works: a clock, compare, table or a flow scene (3-5 boxes)")
    if any(sc.get("kind") == "flow" and not 3 <= len(sc.get("items", [])) <= 5 for sc in scenes):
        problems.append("a flow scene needs 3-5 boxes")
    if scenes:
        last = scenes[-1]
        spoken = config.CTA_KEYWORDS[pick["type"]][0]
        if last.get("kind") != "cta":
            problems.append("the last scene must be kind 'cta'")
        nar = last.get("narration", "")
        if spoken not in nar:
            problems.append(f"the CTA narration must contain the comment word {spoken!r}")
        if not re.search(r"फ़ॉलो|फॉलो", nar) or not re.search(r"बेल|घंटी", nar):
            problems.append("the CTA must ask viewers to follow and press the bell")
        if not re.search(r"शेयर", nar):
            problems.append("the CTA must ask viewers to share")
    chars = [sc["character"]["mood"] for sc in scenes if isinstance(sc.get("character"), dict)]
    if len(chars) < 3 or len(set(chars)) < 3:
        problems.append("the protagonist must appear (visual field 'character') in at least 3 scenes with 3 different moods, e.g. happy, worried, calm; "
                        "a character scene may only have up to 2 items or a phone, never a chart, compare, table, crowd, clock or icons")
    if not 2 <= len(_words(script.get("tagline", ""))) <= 8:
        problems.append("add a 'tagline': the 3-6 word moral of this video")
    src = " ".join(str(v) for v in (pick.get("source") or {}).values())
    for i, sc in enumerate(scenes, 1):
        c = sc.get("crowd")
        if c:
            pct = str(c.get("percent", ""))
            if not pick.get("source") or not (pct in src or pct.rstrip("0").rstrip(".") in src):
                problems.append(f"scene {i}: the crowd percentage {pct} is not in the SOURCE; remove the crowd or use only a real percentage from the SOURCE")
    kws = [k for k in (script.get("topic_keywords") or []) if isinstance(k, str) and k.strip()]
    if len(kws) < 2:
        problems.append("topic_keywords must list 3-6 distinctive words that appear in the narration")
    else:
        body = " ".join(sc.get("narration", "") + " " + sc.get("title", "") for sc in scenes).lower()
        hit = [k for k in kws if k.lower() in body]
        if len(hit) < min(2, len(kws)):
            problems.append(f"the script does not mention its own topic words {kws}; it must clearly be about '{pick['topic']}'")
    return problems


# ------------------------------------------------------------------ Claude: review
def review(script: dict, pick: dict, tomorrow: str | None) -> list[dict]:
    """High-severity content issues from Claude. A reviewer that cannot run never blocks the video."""
    if llm.backend() == "mock":
        return []
    spoken, _ = config.CTA_KEYWORDS[pick["type"]]
    try:
        res = llm.ask_json(REVIEW.format(
            brand=config.BRAND, type=pick["type"], topic=pick["topic"], source_block=_source_block(pick), kw=spoken,
            tomorrow_check=f' and say tomorrow\'s topic "{tomorrow}"' if tomorrow else "",
            script=json.dumps({k: script[k] for k in ("title", "scenes", "caption") if k in script},
                              ensure_ascii=False, indent=1)))
    except Exception as exc:
        print(f"    (content review could not run: {exc}; continuing)")
        return []
    return [i for i in res.get("issues", []) if str(i.get("severity", "")).lower() == "high"]


# ------------------------------------------------------------------ the loop
def _ask_script(prompt: str) -> dict:
    last = None
    for _ in range(3):
        try:
            return llm.ask_json(prompt)
        except Exception as exc:  # a bad answer or a CLI hiccup: ask again
            last = exc
    raise RuntimeError(f"Claude could not write the script: {last}")


def generate(pick: dict, date: str) -> dict:
    pick = dict(pick, _today=date)
    t = pick["type"]
    ser = pick.get("series")
    spoken, shown = config.CTA_KEYWORDS[t]
    tomorrow = ser.get("tomorrow") if ser else None
    series_block = ""
    if ser:
        series_block = (f'This is Day {ser["day"]} of {ser["of"]} of the series "{ser["series"]}" ("चलो, ज़ीरो से सौ तक"). '
                        f"Welcome viewers to it in scene 2.\n")
    base = dict(brand=config.BRAND, type=t, topic=pick["topic"], angle=pick.get("angle", ""),
                source_block=_source_block(pick), series_block=series_block, lesson_block=_lesson_block(ser),
                structure=STRUCTURE[t], cta_spoken=spoken, words_lo=LENGTH[t]["words"][0],
                words_hi=LENGTH[t]["words"][1], secs=LENGTH[t]["secs"],
                tomorrow_line=f'Also say that tomorrow\'s topic is "{tomorrow}".' if tomorrow else "")
    fix, script, issues, problems, notes = "", {}, [], [], []
    for rnd in range(1, MAX_ROUNDS + 1):
        script = repair(_ask_script(PROMPT.format(fix_block=fix, **base)))
        issues = compliance.scan(script)
        problems = validate(script, pick) if llm.backend() != "mock" else []
        reviewed = []
        if not issues and not problems and rnd <= REVIEW_ROUNDS:
            reviewed = review(script, pick, tomorrow)
        if not issues and not problems and not reviewed:
            notes = []
            break
        notes = ([f"compliance: {i['rule']} in {i['where']} ({i['match']})" for i in issues] + problems
                 + [f"review: {i.get('where')}: {i.get('problem')}" for i in reviewed])
        print(f"    script round {rnd}: {len(notes)} problem(s), rewriting")
        for n in notes[:4]:
            print(f"      - {n[:170]}")
        fix = ("\n=== YOUR PREVIOUS DRAFT WAS REJECTED ===\nPrevious draft:\n"
               + json.dumps({k: script[k] for k in ("title", "topic_keywords", "scenes", "caption") if k in script}, ensure_ascii=False)
               + "\nFix EVERY problem below, keep everything that was fine, and write the complete JSON again. "
                 "If a problem is an unsupported fact, DELETE that sentence instead of rewording it; textbook definitions are fine.\n"
               + json.dumps({"compliance": issues, "structure": problems,
                             "editor": [{"where": i.get("where"), "problem": i.get("problem"), "fix": i.get("fix")} for i in reviewed]},
                            ensure_ascii=False))
    if notes:  # still not clean after every round: make it safe in code and carry on (never stop)
        script = repair(compliance.scrub(script))
        left = compliance.scan(script)
        notes.append("auto-fixed in code after the last round" if not left else f"could not remove: {left}")
    script.update({"type": t, "topic": pick["topic"], "date": date, "cta_shown": shown, "cta_spoken": spoken,
                   "series": ser, "source": pick.get("source"), "angle": pick.get("angle", ""), "backend": llm.backend(),
                   "compliance_issues": [], "structure_problems": [], "notes": notes})
    return script
