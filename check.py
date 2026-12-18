"""Step 7: final check. Code checks the facts of the file; Claude reviews script and frames."""
from __future__ import annotations
import json
import pathlib
import re
import subprocess

import compliance
import config
import llm
import timing

REVIEW = """TASK:review_video
You are the last reviewer before a finance-education reel for {brand} (Indian beginners) is posted.
Below are the script (JSON) and a few frames from the finished video. Check:
1. Compliance: any advice, return promise, prediction, or named-stock call? Is the disclaimer visible?
2. Facts: anything that looks invented or not supported by the source? (source is inside the script JSON)
3. Hindi: wrong or awkward Hindi, numbers not spoken as words, broken sentences?
4. Hook: does the first scene grab attention in 2 seconds?
5. Frames: text cut off, overlapping, unreadable, logo missing, wrong CTA keyword?
6. CTA: does it ask to comment the keyword "{kw}", follow and press the bell?

Script:
{script}

Reply with ONE JSON object only:
{{"verdict":"pass" or "fix","issues":[{{"severity":"high|medium|low","where":"...","problem":"...","fix":"..."}}]}}
Use "fix" if any high-severity issue exists."""


def _probe(video: pathlib.Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height",
                          "-show_entries", "format=duration", "-of", "json", str(video)],
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def _volume(video: pathlib.Path) -> dict:
    res = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-af", "volumedetect", "-vn",
                          "-f", "null", "-"], capture_output=True, text=True)
    mean = re.search(r"mean_volume: ([-\d.]+) dB", res.stderr)
    peak = re.search(r"max_volume: ([-\d.]+) dB", res.stderr)
    return {"mean_db": float(mean.group(1)) if mean else None, "peak_db": float(peak.group(1)) if peak else None}


def _frames(video: pathlib.Path, folder: pathlib.Path, n: int = 6) -> list[str]:
    d = timing.duration(video)
    out = []
    for i in range(n):
        t = d * (i + 0.5) / n
        p = folder / f"check_{i + 1}.png"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(video),
                        "-frames:v", "1", "-vf", "scale=540:-1", str(p)], check=True)
        out.append(str(p))
    return out


def run(script: dict, folder: pathlib.Path) -> dict:
    video = folder / "video.mp4"
    problems, warnings = [], []
    info = _probe(video)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    dur = float(info["format"]["duration"])
    if not v or (v["width"], v["height"]) != (config.W, config.H):
        problems.append(f"video size is not {config.W}x{config.H}")
    if not a:
        problems.append("no audio track")
    lo, hi = config.TARGET_SECONDS
    if not lo <= dur <= hi:
        warnings.append(f"length {dur:.0f}s is outside {lo}-{hi}s")
    vol = _volume(video)
    if vol["mean_db"] is not None and vol["mean_db"] < -28:
        warnings.append(f"audio is quiet (mean {vol['mean_db']} dB)")
    if vol["peak_db"] is not None and vol["peak_db"] > -0.1:
        warnings.append("audio may be clipping")
    rule_issues = compliance.scan(script)
    for i in rule_issues:
        problems.append(f"compliance rule: {i['rule']} in {i['where']} ({i['match']})")

    review = {"verdict": "skipped", "issues": []}
    try:
        frames = _frames(video, folder)
        review = llm.ask_json(REVIEW.format(brand=config.BRAND, kw=script["cta_shown"],
                                            script=json.dumps(script, ensure_ascii=False, indent=1)), frames)
    except Exception as exc:
        warnings.append(f"Claude review could not run: {exc}")
    for it in review.get("issues", []):
        if str(it.get("severity", "")).lower() == "high":
            warnings.append(f"frame review: {it.get('where')}: {it.get('problem')}")  # advice only, never blocks
    verdict = "PASS" if not problems else "NEEDS FIX"
    report = {"verdict": verdict, "problems": problems, "warnings": warnings,
              "seconds": round(dur, 1), "audio": vol, "claude_review": review,
              "facts_to_verify": script.get("facts_to_verify", [])}
    (folder / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
