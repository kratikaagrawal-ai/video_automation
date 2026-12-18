#!/usr/bin/env python3
"""Make today's three reels.

  python run_daily.py                      full run (needs ELEVENLABS_* and Claude access)
  python run_daily.py --mock               offline test with fake data and beep audio
  python run_daily.py --only news          just one of: teaching, news, trending
  python run_daily.py --stop-after scripts stop after: topics | scripts | voice | video
  python run_daily.py --date 2026-12-14    a specific folder date

Output: output/<date>/<type>/{script.json, voice.mp3, video.mp4, cover_*.png, caption.txt, report.json}
"""
from __future__ import annotations
import argparse
import datetime as dt
import json
import os
import pathlib
import sys
import traceback

import check
import config
import research
import scriptgen
import series
import timing
import topics
import verify
import voice

STAGES = ["topics", "scripts", "voice", "video"]


def log(msg: str) -> None:
    print(msg, flush=True)


SCRIPT_VERSION = "2026-12-13-v4-flow"  # bump when the prompt changes: older scripts are then rewritten, never reused


def _load_or_write_script(pick: dict, date: str, folder: pathlib.Path, t: str, reuse: bool = False) -> dict:
    import llm
    sp = folder / "script.json"
    if sp.exists():
        try:
            old = json.loads(sp.read_text(encoding="utf-8"))
        except Exception:
            old = {}
        if reuse and old.get("scenes"):  # a redo of voice or video: the saved script is kept exactly as it is
            log(f"  [{t}] keeping the saved script")
            return old
        if (old.get("version") == SCRIPT_VERSION and old.get("backend") == llm.backend()
                and old.get("topic") == pick["topic"] and old.get("scenes")):
            log(f"  [{t}] reusing today's script")
            return old
    log(f"  [{t}] writing script: {pick['topic']}")
    script = scriptgen.generate(pick, date)
    script["version"] = SCRIPT_VERSION
    sp.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    return script


def make_one(pick: dict, date: str, folder: pathlib.Path, stop_after: str, mock: bool, reuse: bool = False) -> dict:
    """Script -> voice FIRST -> video timed to the voice -> content check. Needs no human: every problem found is
    fixed here (rewrite, re-voice, re-render); a video is always delivered, with notes about what was fixed."""
    t = pick["type"]
    folder.mkdir(parents=True, exist_ok=True)
    result = {"type": t, "topic": pick["topic"], "status": "started"}
    vrec = {"story": pick.get("verification") or {}}
    if vrec["story"].get("status") in ("hold", "stale"):  # gate 1+2: old, single-source or unconfirmed news is never made
        (folder / "verification.json").write_text(json.dumps(vrec, ensure_ascii=False, indent=2), encoding="utf-8")
        why = "; ".join(vrec["story"].get("reasons", []))
        log(f"  [{t}] HELD, not made: {why}")
        return {**result, "status": f"HELD (not verified): {why}"}

    script = _load_or_write_script(pick, date, folder, t, reuse)
    if not mock:  # gate 3: every time-sensitive claim in the finished script is checked against the source
        vrec["script"] = verify.check_script(script, pick, date)
        (folder / "verification.json").write_text(json.dumps(vrec, ensure_ascii=False, indent=2), encoding="utf-8")
        if vrec["script"]["status"] == "hold":
            why = "; ".join(vrec["script"]["reasons"])
            log(f"  [{t}] HELD after the script check: {why}")
            return {**result, "status": f"HELD (claim check): {why}", "problems": vrec["script"].get("issues", [])}
    (folder / "narration.txt").write_text(voice.narration(script), encoding="utf-8")
    src = script.get("source") or {}
    src_line = ""
    if src.get("title") and verify.parse_time(src.get("published")):
        when = verify.parse_time(src["published"]).astimezone(verify.IST).strftime("%d %b %Y")
        src_line = f"Source: {src.get('source', '')}, {when}\n\n"
    (folder / "caption.txt").write_text(script.get("caption", "") + "\n\n" + src_line + " ".join(script.get("hashtags", [])),
                                        encoding="utf-8")
    # The same words, ready to paste into ElevenLabs (Text to Speech or Producer): one scene per paragraph, pause tags in place.
    # Make the voice there, export it, save it in THIS folder as my_voice.mp3, then run the same command again.
    (folder / "elevenlabs_script.txt").write_text(
        "\n\n".join(sc["narration"].strip() for sc in script["scenes"]) + "\n", encoding="utf-8")
    notes = list(script.get("notes") or [])
    if stop_after == "scripts":
        return {**result, "status": "script ready", "problems": notes}

    mine = next((folder / f"my_voice.{e}" for e in ("mp3", "wav", "m4a") if (folder / f"my_voice.{e}").exists()), None)
    if not mine and not mock and os.environ.get("VOICE_SOURCE", "producer") == "producer":
        # The API voice is not as good as ElevenLabs Producer, so Producer is driven through the browser (your logged-in session).
        try:
            import voice_producer
            log(f"  [{t}] making the voice in ElevenLabs Producer (browser)")
            mine = voice_producer.make(script, folder, log)
        except Exception as exc:  # a video is still delivered, with the API voice, and the note says so
            log(f"  [{t}] Producer voice failed ({exc}); falling back to the API voice")
            notes.append(f"Producer voice failed ({exc}); used the API voice instead")
    log(f"  [{t}] using YOUR voice file {mine.name} (from ElevenLabs Producer)" if mine else f"  [{t}] making the voice-over first")
    audio = voice.synthesize(script, folder, keep=reuse)
    log(f"  [{t}] voice ready: {audio.name}")
    if stop_after == "voice":
        return {**result, "status": "voice ready"}

    import qa
    import render
    word_times = voice.load_word_times(folder, script)
    script["_word_times"] = word_times
    bounds = timing.scene_bounds(audio, [s["narration"] for s in script["scenes"]], word_times)
    log(f"  [{t}] building the video around the voice ({'exact word timing' if word_times else 'timing from pauses'})")
    info, report, rep = {}, {}, {"findings": [], "verdict": "PASS"}
    for attempt in (1, 2, 3):
        info = render.render_video(script, bounds, audio, folder)
        report = check.run(script, folder)
        rep = qa.run_qa(qa.Context(folder, script, audio, bounds, profile=t if t in qa.PROFILES else "teaching",
                                   word_times=word_times))
        content = [f for f in rep["findings"] if f["level"] == "ALERT"]
        if not content and not report["problems"]:
            break
        log(f"  [{t}] found {len(content) + len(report['problems'])} problem(s); fixing and rebuilding (try {attempt})")
        notes += [f"fixed by rebuilding: {f['message']}" for f in content] + report["problems"]
        for stale in (folder / "frames").glob("*"):
            stale.unlink(missing_ok=True)
    left = [f"{f['check']}: {f['message']}" for f in rep["findings"] if f["level"] == "ALERT"] + report["problems"]
    qa.alert(rep, f"{t}: {pick['topic']}", folder, notify=False)
    status = "PASS" if not left else "PASS (with notes)"
    if not mock and t in ("news", "trending"):  # gate 4: the story must still be fresh at the moment the video is done
        age = verify.age_hours(script.get("source"), dt.datetime.now(dt.timezone.utc))
        if age is None or age > verify.MAX_AGE_HOURS:
            status = f"HOLD, do not post: the story is now {age if age is None else round(age)}h old"
        else:
            notes.append(f"story verified, {age:.0f}h old at render time; run: python verify.py --recheck output/{date} before posting")
    result.update(status=status, seconds=info["seconds"], problems=notes + [f"still open: {x}" for x in left],
                  warnings=report["warnings"])
    if not mock and t == "teaching" and script.get("series"):
        series.mark_made(script["series"]["day"])
    return result


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=dt.date.today().isoformat())
    ap.add_argument("--only", choices=config.VIDEO_TYPES)
    ap.add_argument("--stop-after", choices=STAGES, default="video")
    ap.add_argument("--mock", action="store_true", help="offline test with fake data")
    a = ap.parse_args()
    if a.mock:
        os.environ["VC_MOCK"] = "1"
    import llm
    log(f"Claude backend: {llm.backend()}")

    day_dir = config.OUT / a.date
    day_dir.mkdir(parents=True, exist_ok=True)
    tp = day_dir / "topics.json"
    if tp.exists():
        picks = json.loads(tp.read_text(encoding="utf-8"))
        log("Reusing today's topics.json")
    else:
        log("1. Researching today's finance and trading news")
        cands = research.collect()
        (day_dir / "candidates.json").write_text(json.dumps(cands, ensure_ascii=False, indent=2), encoding="utf-8")
        log(f"   {len(cands)} fresh items found; asking Claude to pick three topics")
        picks = topics.select(cands, a.date)
        tp.write_text(json.dumps(picks, ensure_ascii=False, indent=2), encoding="utf-8")
    cp = day_dir / "candidates.json"
    log("   verifying the news and trending stories (fresh, 2+ publishers, facts agree)")
    picks = verify.verify_picks(picks, json.loads(cp.read_text(encoding="utf-8")) if cp.exists() else [], a.date)
    tp.write_text(json.dumps(picks, ensure_ascii=False, indent=2), encoding="utf-8")
    for p in picks:
        log(f"   {p['type']:9} {p['topic']}")
    if a.stop_after == "topics":
        return 0

    results = []
    for p in picks:
        if a.only and p["type"] != a.only:
            continue
        log(f"2. {p['type']} reel")
        try:
            results.append(make_one(p, a.date, day_dir / p["type"], a.stop_after, a.mock))
        except Exception as exc:
            traceback.print_exc()
            results.append({"type": p["type"], "topic": p["topic"], "status": f"error: {exc}"})

    lines = [f"# {a.date}", ""]
    for r in results:
        lines.append(f"- {r['type']}: {r['topic']} -> {r['status']}")
        for k in ("detail", "problems", "warnings"):
            if r.get(k):
                lines.append(f"    {k}: {r[k]}")
    (day_dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    log("\n" + "\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
