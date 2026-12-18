"""The seven agents. Each reads its own instruction file in agents/*.md, does one job, hands on a result."""
from __future__ import annotations
import base64
import json
import os
import pathlib
import re
import shutil
import subprocess

import requests

import config
import llm
import timing

from . import compliance_rules
from .templates import REQUIRED_DISCLAIMER, TEMPLATES

HERE = pathlib.Path(__file__).resolve().parent
HOUSE_VOICE_SETTINGS = {"stability": 0.5, "similarity_boost": 0.75, "style": 0.0, "speed": 1.0}


class Blocked(RuntimeError):
    """The Compliance agent said no (never retried)."""


def instructions(name: str) -> str:
    return (HERE / "agents" / f"{name}.md").read_text(encoding="utf-8")


def strip_tags(t: str) -> str:
    return re.sub(r"\[[^\]]*\]", " ", t or "")


# ----------------------------------------------------------------------------- 1. Script
SCRIPT_PROMPT = """TASK:reel_script
{rules}

{script_md}

VISUAL FIELDS
{visuals}

FORMAT: {fmt} ({label}). Template guide: {guide}
Scenes allowed: {smin} to {smax}.
{gate_line}
{proof_line}
TOPIC: {topic}
{source_block}
Today is {date}. Reply with ONE JSON object only."""

STRUCTURE_PROMPT = """TASK:structure_script
{rules}

{script_md}

The user already wrote the voice script below. Keep every word of the narration exactly; only split it into scenes and add
on-screen text and visuals. Do not add or change claims.

FORMAT: {fmt} ({label}). Scenes allowed: {smin} to {smax}. {proof_line}
VISUAL FIELDS
{visuals}

USER SCRIPT:
{text}

Reply with ONE JSON object only."""


def validate_script(script: dict, fmt: str) -> list[str]:
    t = TEMPLATES[fmt]
    lo, hi = t["scenes"]
    problems = []
    scenes = script.get("scenes") or []
    if not lo <= len(scenes) <= hi:
        problems.append(f"need {lo}-{hi} scenes, got {len(scenes)}")
    for i, sc in enumerate(scenes):
        if sc.get("kind") not in ("hook", "points", "steps", "flow", "warning", "cta"):
            problems.append(f"scene {i+1}: bad kind {sc.get('kind')!r}")
        if not (sc.get("narration") or "").strip():
            problems.append(f"scene {i+1}: empty narration")
        if len(sc.get("items") or []) > 4:
            problems.append(f"scene {i+1}: more than 4 items")
        if sc.get("mood") and (sc.get("chart") or sc.get("compare") or sc.get("table") or sc.get("anatomy") or sc.get("proof")):
            problems.append(f"scene {i+1}: mood cannot be combined with another visual")
    if scenes:
        if scenes[0].get("kind") != "hook":
            problems.append("first scene must be kind 'hook'")
        if scenes[-1].get("kind") != "cta":
            problems.append("last scene must be kind 'cta'")
    words = len(strip_tags(" ".join(s.get("narration", "") for s in scenes)).split())
    if not 60 <= words <= 110:
        problems.append(f"narration is {words} words; need 70-100 (30-38 s of speech)")
    num = str(script.get("hook_number", "")).strip()
    if not num:
        problems.append("hook_number missing")
    elif scenes:
        first = json.dumps(scenes[0], ensure_ascii=False)
        if num not in first:
            problems.append(f"hook number {num!r} is not on screen in scene 1")
    return problems


def script_agent(topic: str, fmt: str, source: str | None, gated: bool, proof_available: bool,
                 date: str, text_script: str | None = None) -> dict:
    t = TEMPLATES[fmt]
    rules, smd = instructions("house_rules"), instructions("script")
    visuals = instructions("visuals_reference")
    proof_line = ("A PROOF IMAGE IS AVAILABLE: include exactly one scene with a \"proof\" field."
                  if proof_available else 'No proof image: do NOT use the "proof" field.')
    fix = ""
    last: list[str] = []
    for attempt in range(2):
        if text_script:
            prompt = STRUCTURE_PROMPT.format(rules=rules, script_md=smd, fmt=fmt, label=t["label"], smin=t["scenes"][0],
                                             smax=t["scenes"][1], proof_line=proof_line, visuals=visuals, text=text_script)
        else:
            prompt = SCRIPT_PROMPT.format(
                rules=rules, script_md=smd, visuals=visuals, fmt=fmt, label=t["label"], guide=t["guide"],
                smin=t["scenes"][0], smax=t["scenes"][1], topic=topic, date=date, proof_line=proof_line,
                gate_line=("GATED: the closing line asks to comment the word LINK for the checklist." if gated
                           else "UNGATED: closing line asks only to follow; no comment keyword."),
                source_block=(f"SOURCE (the only facts you may use):\n{source}\n" if source else ""))
        script = llm.ask_json(prompt + fix)
        last = validate_script(script, fmt)
        if not last:
            return script
        fix = "\n\nYour last answer had these problems, fix all of them:\n- " + "\n- ".join(last)
    raise RuntimeError("script failed validation twice: " + "; ".join(last))


# ----------------------------------------------------------------------------- 2. Compliance
REVIEW_PROMPT = """TASK:compliance_review
{md}

Required disclaimer: {disc}
SCRIPT / CAPTION JSON:
{script}

Reply JSON only: {{"verdict":"pass"|"block","reasons":["..."]}}"""


def compliance_agent(script: dict, caption: bool = False) -> dict:
    issues = compliance_rules.scan(script)
    if caption and REQUIRED_DISCLAIMER not in (script.get("caption") or ""):
        issues.append({"where": "caption", "rule": "missing_disclaimer", "match": "caption lacks the disclaimer"})
    verdict = {"rules": issues, "ai": None, "verdict": "pass", "reasons": []}
    if issues:
        verdict.update(verdict="block", reasons=[f"{i['rule']} in {i['where']}: {i['match']}" for i in issues])
        return verdict  # rules alone can block; no need to ask the model
    try:
        ai = llm.ask_json(REVIEW_PROMPT.format(md=instructions("compliance"), disc=REQUIRED_DISCLAIMER,
                                               script=json.dumps(script, ensure_ascii=False, indent=1)))
        verdict["ai"] = ai
        if ai.get("verdict") != "pass":
            verdict.update(verdict="block", reasons=ai.get("reasons") or ["AI reviewer was not sure"])
    except Exception as exc:  # unsure or error = block
        verdict.update(verdict="block", reasons=[f"AI reviewer failed ({exc}); blocked to be safe"])
    return verdict


# ----------------------------------------------------------------------------- 3. Voice
def _words(script: dict) -> list[list[str]]:
    return [strip_tags(s["narration"]).split() for s in script["scenes"]]


def voice_agent(script: dict, folder: pathlib.Path, mock: bool) -> dict:
    """ElevenLabs text-to-speech ONLY. Returns {"audio": path, "bounds": [...], "word_times": {...} or None}."""
    out = folder / "voice.mp3"
    per_scene = _words(script)
    if mock:
        import voice
        voice._mock_audio(script, out)
        return {"audio": out, "bounds": timing.scene_bounds(out, [s["narration"] for s in script["scenes"]]),
                "word_times": None}
    key, vid = os.environ.get("ELEVENLABS_API_KEY"), os.environ.get("ELEVENLABS_VOICE_ID")
    if not key or not vid:
        raise RuntimeError("ELEVENLABS_API_KEY / ELEVENLABS_VOICE_ID not set")
    text = "\n\n".join(" ".join(w) for w in per_scene)
    body = {"text": text, "model_id": config.ELEVEN_MODEL, "voice_settings": HOUSE_VOICE_SETTINGS}
    r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}/with-timestamps?output_format=mp3_44100_128",
                      headers={"xi-api-key": key, "Content-Type": "application/json"}, json=body, timeout=300)
    word_times = None
    if r.status_code == 200:
        j = r.json()
        out.write_bytes(base64.b64decode(j["audio_base64"]))
        al = j.get("alignment") or j.get("normalized_alignment") or {}
        word_times = _align(al, per_scene)
    elif r.status_code in (400, 404, 422):  # model without timestamps: plain TTS, estimated timings
        r2 = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{vid}?output_format=mp3_44100_128",
                           headers={"xi-api-key": key, "Content-Type": "application/json"}, json=body, timeout=300)
        if r2.status_code != 200:
            raise RuntimeError(f"ElevenLabs {r2.status_code}: {r2.text[:200]}")
        out.write_bytes(r2.content)
    else:
        raise RuntimeError(f"ElevenLabs {r.status_code}: {r.text[:200]}")
    if word_times:
        d = timing.duration(out)
        starts = [word_times[str(i)][0][0] for i in range(len(per_scene))]
        bounds = [(0.0 if i == 0 else starts[i], starts[i + 1] if i + 1 < len(starts) else d) for i in range(len(starts))]
    else:
        bounds = timing.scene_bounds(out, [s["narration"] for s in script["scenes"]])
    return {"audio": out, "bounds": bounds, "word_times": word_times}


def _align(al: dict, per_scene: list[list[str]]) -> dict | None:
    chars, st, en = al.get("characters"), al.get("character_start_times_seconds"), al.get("character_end_times_seconds")
    if not chars or not st or not en:
        return None
    words, cur, s0 = [], "", 0.0
    for ch, a, b in zip(chars, st, en):
        if ch.isspace():
            if cur:
                words.append((cur, s0, last_end))
                cur = ""
            continue
        if not cur:
            s0 = a
        cur += ch
        last_end = b
    if cur:
        words.append((cur, s0, last_end))
    if len(words) != sum(len(w) for w in per_scene):
        return None
    out, k = {}, 0
    for i, ws in enumerate(per_scene):
        out[str(i)] = [[words[k + j][1], words[k + j][2]] for j in range(len(ws))]
        k += len(ws)
    return out


# ----------------------------------------------------------------------------- 4. Render
def render_agent(script: dict, voice_res: dict, folder: pathlib.Path) -> dict:
    import render
    fmt = script["format"]
    script["theme"] = {"label": TEMPLATES[fmt]["label"], "accent": TEMPLATES[fmt]["accent"]}
    script["safe"] = True
    script["end_seconds"] = 3.0
    script.setdefault("cta_shown", "")
    script.pop("series", None)
    if voice_res.get("word_times"):
        script["_word_times"] = voice_res["word_times"]
    info = render.render_video(script, voice_res["bounds"], voice_res["audio"], folder)
    return info


# ----------------------------------------------------------------------------- 5. Quality
def quality_agent(script: dict, folder: pathlib.Path, voice_res: dict, mock: bool) -> dict:
    """Same reusable checks as every other video (qa.py), with the strict 'reel' profile."""
    import qa
    rep = qa.run_qa(qa.Context(folder, script, voice_res["audio"], voice_res["bounds"], "reel", voice_res.get("word_times")))
    detail = {}
    for f in rep["findings"]:
        if f["level"] == "ALERT":
            detail.setdefault(f["check"], []).append(f["message"])
    checks = {name: {"pass": status != "FAIL", "detail": "; ".join(detail.get(name, [])[:3]) or "ok"}
              for name, status in rep["checks"].items()}
    return {"pass": rep["verdict"] == "PASS", "checks": checks, "warnings": [f["message"] for f in rep["findings"] if f["level"] == "WARN"]}


# ----------------------------------------------------------------------------- 6. Caption
CAPTION_PROMPT = """TASK:reel_caption
{md}

Hook number: {num}
Source to credit: {source}
Script (for context):
{script}
"""


def caption_agent(script: dict, source_name: str) -> dict:
    j = llm.ask_json(CAPTION_PROMPT.format(md=instructions("caption"), num=script.get("hook_number", ""),
                                           source=source_name or "our own work",
                                           script=json.dumps(script["scenes"], ensure_ascii=False)))
    lines = [j.get("caption", "").strip()]
    if not re.search(r"^source:", lines[0], flags=re.I | re.M):
        lines.append(f"Source: {source_name or 'MySamriddhi'}")
    ra = compliance_rules.ra_line()
    if (script.get("format") == "ra_explains" or script.get("ra_line")) and ra:
        lines.append(ra)
    lines.append(REQUIRED_DISCLAIMER)
    caption = "\n".join(lines)
    tags = " ".join(j.get("hashtags") or [])
    return {"caption": caption, "hashtags": tags}


# ----------------------------------------------------------------------------- 7. Packager
def packager_agent(folder: pathlib.Path, script: dict, voice_res: dict | None, caption: dict | None,
                   comp: dict | None, quality: dict | None, status: str, reason: str) -> dict:
    folder.mkdir(parents=True, exist_ok=True)
    clean = {k: v for k, v in script.items() if not k.startswith("_")}
    (folder / "script.json").write_text(json.dumps(clean, ensure_ascii=False, indent=2), encoding="utf-8")
    if voice_res and voice_res.get("word_times"):
        (folder / "word_timings.json").write_text(json.dumps(voice_res["word_times"]), encoding="utf-8")
    if caption:
        (folder / "caption.txt").write_text(caption["caption"] + "\n\n" + caption["hashtags"], encoding="utf-8")
    if comp:
        (folder / "compliance.json").write_text(json.dumps(comp, ensure_ascii=False, indent=2), encoding="utf-8")
    if quality:
        (folder / "quality.json").write_text(json.dumps(quality, ensure_ascii=False, indent=2), encoding="utf-8")
    if (folder / "video.mp4").exists():
        shutil.copy(folder / "video.mp4", folder / "reel.mp4")
        (folder / "video.mp4").unlink()
    for junk in ("frames", "timeline.txt"):
        p = folder / junk
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
        elif p.exists():
            p.unlink()
    if (folder / "voice.mp3").exists() and not (folder / "voice.mp3").stat().st_size:
        (folder / "voice.mp3").unlink()
    res = {"status": status, "reason": reason, "folder": str(folder)}
    (folder / "result.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    return res
