"""Strict QA for every video. One set of small reusable checks; each video type is just a profile (which rules apply).

A single small mismatch raises an ALERT and fails the video. Warnings never fail it.

  from qa import Context, run_qa, alert
  report = run_qa(Context(folder, script, audio, bounds, profile="teaching"))

  python qa.py output/series/day02 [--profile teaching|news|trending|reel]    re-test a finished folder
"""
from __future__ import annotations
import datetime as dt
import json
import os
import pathlib
import re
import subprocess
import sys
from dataclasses import dataclass, field

import compliance
import config
import timing
import voice

# Which rules apply to which video type. Everything else is shared.
PROFILES = {
    "teaching": dict(length=(40, 110), safe="warn", hook=False, series=True, cta=True, disclaimer="hi"),
    "news": dict(length=(40, 100), safe="warn", hook=False, series=False, cta=True, disclaimer="hi"),
    "trending": dict(length=(40, 100), safe="warn", hook=False, series=False, cta=True, disclaimer="hi"),
    "reel": dict(length=(30, 45), safe="alert", hook=True, series=False, cta=False, disclaimer="en"),
}


@dataclass
class Context:
    folder: pathlib.Path
    script: dict
    audio: pathlib.Path
    bounds: list
    profile: str = "teaching"
    word_times: dict | None = None
    cache: dict = field(default_factory=dict)

    @property
    def rules(self) -> dict:
        return PROFILES[self.profile]

    @property
    def video(self) -> pathlib.Path:
        for n in ("video.mp4", "reel.mp4"):
            if (self.folder / n).exists():
                return self.folder / n
        return self.folder / "video.mp4"


CHECKS: list = []

# Only these checks are about CONTENT (what the video says and shows). They can fail a video, and a failure is healed
# automatically (re-render, or rewrite). Every other check is technical: it is reported as a warning and never blocks.
CONTENT = {"files_present", "built_from_current_files", "narration_file", "caption_text_and_timing",
           "screen_text_matches_script", "compliance_scan", "cta_keyword", "series_consistency"}


def check(fn):
    """Register a check. It returns a list of (level, message); empty means it passed."""
    CHECKS.append(fn)
    return fn


def A(msg): return ("ALERT", msg)
def W(msg): return ("WARN", msg)


def _run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def _probe(path) -> dict:
    return json.loads(_run(["ffprobe", "-v", "error", "-show_entries",
                            "stream=codec_type,codec_name,width,height,pix_fmt,r_frame_rate,sample_rate,duration",
                            "-show_entries", "format=duration", "-of", "json", str(path)]).stdout or "{}")


def _timeline(ctx: Context) -> tuple[list[str], list[float]] | None:
    f = ctx.folder / "timeline.txt"
    if not f.exists():
        return None
    lines = f.read_text(encoding="utf-8").splitlines()
    return ([l.split("'")[1] for l in lines if l.startswith("file")],
            [float(l.split()[1]) for l in lines if l.startswith("duration")])


# ---------------------------------------------------------------- shared components
@check
def files_present(ctx):
    need = [ctx.video, ctx.audio, ctx.folder / "script.json"]
    if ctx.profile != "reel":
        need += [ctx.folder / "caption.txt", ctx.folder / "cover_9x16.png"]
    return [A(f"missing or empty file: {p.name}") for p in need if not p.exists() or p.stat().st_size == 0]


@check
def built_from_current_files(ctx):
    """The video must have been built from exactly this script and this voice file (catches edits after rendering)."""
    import render
    m = ctx.folder / "render_manifest.json"
    if not m.exists():
        return [A("render_manifest.json missing: cannot prove the video matches the script and voice")]
    old, now = json.loads(m.read_text(encoding="utf-8")), render.fingerprint(ctx.script, ctx.audio)
    out = []
    if old.get("script") != now["script"]:
        out.append(A("the script was changed after the video was rendered (video shows old text)"))
    if old.get("audio") != now["audio"]:
        out.append(A("the voice file was replaced after the video was rendered"))
    return out


@check
def video_format(ctx):
    info, out = _probe(ctx.video), []
    v = next((s for s in info.get("streams", []) if s["codec_type"] == "video"), None)
    a = next((s for s in info.get("streams", []) if s["codec_type"] == "audio"), None)
    if not v:
        return [A("no video stream")]
    if (v["width"], v["height"]) != (config.W, config.H):
        out.append(A(f"size is {v['width']}x{v['height']}, expected {config.W}x{config.H}"))
    if v.get("codec_name") != "h264" or v.get("pix_fmt") != "yuv420p":
        out.append(A(f"video is {v.get('codec_name')}/{v.get('pix_fmt')}, expected h264/yuv420p (may not play on phones)"))
    n, d = (v.get("r_frame_rate") or "0/1").split("/")
    if abs(int(n) / max(1, int(d)) - config.FPS) > 0.1:
        out.append(A(f"frame rate {n}/{d}, expected {config.FPS}"))
    if not a:
        out.append(A("no audio track in the video"))
    elif a.get("codec_name") != "aac":
        out.append(A(f"audio is {a.get('codec_name')}, expected aac"))
    return out


@check
def av_duration(ctx):
    info = _probe(ctx.video)
    vd = float(info["format"]["duration"])
    ad = timing.duration(ctx.audio)
    end = float(ctx.script.get("end_seconds", config.END_CARD_SECONDS))
    out = []
    if abs(vd - (ad + end)) > 0.25:
        out.append(A(f"video is {vd:.2f}s but voice {ad:.2f}s + end card {end:.1f}s = {ad + end:.2f}s"))
    sd = {s["codec_type"]: float(s.get("duration") or vd) for s in info["streams"]}
    if "audio" in sd and "video" in sd and abs(sd["audio"] - sd["video"]) > 0.15:
        out.append(A(f"audio track {sd['audio']:.2f}s vs video track {sd['video']:.2f}s do not match"))
    lo, hi = ctx.rules["length"]
    if not lo <= vd <= hi:
        out.append(A(f"length {vd:.1f}s is outside {lo}-{hi}s"))
    return out


@check
def scene_timeline(ctx):
    b, ad, out = ctx.bounds, timing.duration(ctx.audio), []
    if len(b) != len(ctx.script["scenes"]):
        return [A(f"{len(b)} timed scenes but {len(ctx.script['scenes'])} scenes in the script")]
    if abs(b[0][0]) > 0.05:
        out.append(A(f"first scene starts at {b[0][0]:.2f}s, not 0"))
    if abs(b[-1][1] - ad) > 0.1:
        out.append(A(f"last scene ends at {b[-1][1]:.2f}s but the voice is {ad:.2f}s"))
    for i, (s, e) in enumerate(b):
        if e - s < 1.0:
            out.append(A(f"scene {i + 1} lasts only {e - s:.2f}s"))
        if i and abs(s - b[i - 1][1]) > 0.05:
            out.append(A(f"gap or overlap between scene {i} and {i + 1}"))
    return out


@check
def caption_text_and_timing(ctx):
    import render
    chunks = render._chunks(dict(ctx.script, _word_times=ctx.word_times or {}), ctx.bounds)
    ad, out = timing.duration(ctx.audio), []
    for i, sc in enumerate(ctx.script["scenes"]):
        want = re.sub(r"\[[^\]]*\]", " ", sc.get("narration", "")).split()
        got = [w for ch in chunks[i] for (w, _, _) in ch]
        if want != got:
            out.append(A(f"scene {i + 1}: caption words differ from the narration"))
        bad = [w for w in got if re.search(r"[\[\]*]", w)]
        if bad:
            out.append(A(f"scene {i + 1}: stray markup in captions: {bad[:3]}"))
        a, b = ctx.bounds[i]
        for ch in chunks[i]:
            for w, t0, t1 in ch:
                if t1 < t0 - 1e-6 or t0 < a - 0.1 or t1 > b + 0.1:
                    out.append(W(f"scene {i + 1}: word '{w}' timed outside its scene"))
                    break
    flat = [t for scene in chunks for ch in scene for (_, t0, t1) in ch for t in (t0, t1)]
    if flat and any(y < x - 1e-6 for x, y in zip(flat, flat[1:])):
        out.append(W("caption word times go backwards"))
    if flat and abs(flat[-1] - ad) > 0.6:
        out.append(W(f"last caption word ends at {flat[-1]:.2f}s but the voice ends at {ad:.2f}s"))
    if not ctx.word_times:
        out.append(W("caption timing is estimated from the audio (no exact word timings)"))
    return out


@check
def narration_file(ctx):
    f = ctx.folder / "narration.txt"
    if f.exists() and f.read_text(encoding="utf-8").strip() != voice.narration(ctx.script).strip():
        return [A("narration.txt does not match the script (the voice may have read an older script)")]
    return []


@check
def loudness(ctx):
    r = _run(["ffmpeg", "-hide_banner", "-i", str(ctx.video), "-af", "volumedetect", "-vn", "-f", "null", "-"])
    mean = re.search(r"mean_volume: ([-\d.]+) dB", r.stderr)
    peak = re.search(r"max_volume: ([-\d.]+) dB", r.stderr)
    out = []
    if not mean:
        return [A("could not measure the audio level")]
    m, p = float(mean.group(1)), float(peak.group(1))
    if m < -26:
        out.append(A(f"audio too quiet (mean {m} dB)"))
    if m > -9:
        out.append(A(f"audio too loud (mean {m} dB)"))
    if p > -0.5:
        out.append(A(f"audio may clip (peak {p} dB)"))
    return out


@check
def silence_gaps(ctx):
    ad = timing.duration(ctx.audio)
    return [A(f"{e - s:.1f}s of silence at {s:.1f}s inside the narration") for s, e in timing.silences(ctx.audio, min_len=1.5)
            if s > 0.3 and e < ad - 0.3]


@check
def black_frames(ctx):
    r = _run(["ffmpeg", "-hide_banner", "-i", str(ctx.video), "-vf", "blackdetect=d=0.4:pix_th=0.08", "-an", "-f", "null", "-"])
    return [A(f"black frames at {m}s for {d}s") for m, d in re.findall(r"black_start:([\d.]+).*?black_duration:([\d.]+)", r.stderr)]


@check
def still_shots(ctx):
    tl = _timeline(ctx)
    if not tl:
        return [W("timeline.txt missing: could not check for still shots")]
    files, durs = tl
    out = []
    if max(durs) > 3.05:
        out.append(A(f"a shot stays still for {max(durs):.2f}s (limit 3s)"))
    vd = float(_probe(ctx.video)["format"]["duration"])
    if abs(sum(durs) - vd) > 0.15:
        out.append(A(f"frames add up to {sum(durs):.2f}s but the video is {vd:.2f}s"))
    bad = [pathlib.Path(f).name for f in files if not pathlib.Path(f).exists()]
    if bad:
        out.append(A(f"frames missing: {bad[:3]}"))
    return out


@check
def first_frame_hook(ctx):
    if not ctx.rules["hook"]:
        return []
    tl, num = _timeline(ctx), str(ctx.script.get("hook_number", "")).strip()
    if not num:
        return [A("no hook number in the script")]
    out = []
    if num not in json.dumps(ctx.script["scenes"][0], ensure_ascii=False):
        out.append(A(f"hook number {num!r} is not on screen in scene 1"))
    if tl and not pathlib.Path(tl[0][0]).name.startswith("s1_0_n_100"):
        out.append(A("first frame is an animation frame, not the full hook"))
    return out


def _render_pass(ctx: Context) -> dict:
    """Open every scene in a browser once; measure boxes, read the text, read the footer."""
    if "pass" in ctx.cache:
        return ctx.cache["pass"]
    import render
    from playwright.sync_api import sync_playwright
    th = ctx.script.get("theme") or {}
    meta = {"tag": f'DAY {ctx.script["series"]["day"]} / {ctx.script["series"]["of"]}' if ctx.script.get("series") else "",
            "cta_shown": ctx.script.get("cta_shown", ""), "nscenes": len(ctx.script["scenes"]),
            "chunks": render._chunks(dict(ctx.script, _word_times=ctx.word_times or {}), ctx.bounds),
            "label": th.get("label", ""), "accent": th.get("accent", "#ffc83d"), "safe": bool(ctx.script.get("safe")),
            "disclaimer": " • ".join(x for x in (ctx.script.get("disclaimer"), ctx.script.get("ra_line")) if x)}
    js = """() => { const o=[]; for (const s of ['.main > *','.cap div']) document.querySelectorAll(s).forEach(e=>{
        const r=e.getBoundingClientRect(); o.push([s,r.left,r.top,r.right,r.bottom,e.scrollWidth>e.clientWidth+2]);}); return o; }"""
    res = {"boxes": [], "text": [], "foot": []}
    with sync_playwright() as pw:
        try:
            b = pw.chromium.launch()
        except Exception:
            b = pw.chromium.launch(channel="chrome")
        page = b.new_page(viewport={"width": config.W, "height": config.H})
        for i, sc in enumerate(ctx.script["scenes"]):
            ch = meta["chunks"][i]
            page.set_content(render.scene_html(sc, render.reveal_count(sc), meta, 1.0, False, None, i, (0, 0) if ch else None))
            page.evaluate("document.fonts.ready")
            page.evaluate(render.FIT_JS)
            res["boxes"].append(page.evaluate(js))
            res["text"].append(re.sub(r"\s+", " ", page.inner_text(".main")).strip())
            res["foot"].append(page.inner_text(".foot").strip())
        b.close()
    ctx.cache["pass"] = res
    return res


@check
def screen_layout(ctx):
    rp, out = _render_pass(ctx), []
    mode = ctx.rules["safe"]
    for i, boxes in enumerate(rp["boxes"]):
        for sel, l, t, r, bt, clipped in boxes:
            if l < -1 or r > config.W + 1:
                out.append(A(f"scene {i + 1}: {sel} runs off the screen"))
            if clipped:
                out.append(A(f"scene {i + 1}: {sel} text is cut off"))
            if (r > 965 and bt > 1150 and t < 1650) or bt > 1650:
                out.append((("ALERT" if mode == "alert" else "WARN"),
                            f"scene {i + 1}: {sel} sits under Instagram's buttons/bottom bar"))
    return out


@check
def screen_text_matches_script(ctx):
    rp, out = _render_pass(ctx), []
    for i, sc in enumerate(ctx.script["scenes"]):
        for t in [sc.get("title", "")] + list(sc.get("items", [])):
            clean = re.sub(r"\s+", " ", t.replace("**", "")).strip()
            if clean and clean not in rp["text"][i]:
                out.append(A(f"scene {i + 1}: '{clean}' is in the script but not on screen"))
    want = config.DISCLAIMER_HI if ctx.rules["disclaimer"] == "hi" else "Education, not investment advice"
    for i, f in enumerate(rp["foot"]):
        if want not in f:
            out.append(A(f"scene {i + 1}: required disclaimer line missing on screen"))
    return out


@check
def compliance_scan(ctx):
    issues = compliance.scan(ctx.script)
    if ctx.profile == "reel":
        from reel_maker import compliance_rules
        issues = compliance_rules.scan(ctx.script)
    return [A(f"compliance: {i['rule']} in {i['where']} ({i['match']})") for i in issues]


@check
def cta_keyword(ctx):
    if not ctx.rules["cta"]:
        return []
    kw = config.CTA_KEYWORDS.get(ctx.script.get("type"))
    last = ctx.script["scenes"][-1]
    out = []
    if last.get("kind") != "cta":
        out.append(A("last scene is not the call-to-action"))
    if kw:
        if kw[0] not in last.get("narration", ""):
            out.append(A(f"the voice never says the comment word '{kw[0]}' in the last scene"))
        if ctx.script.get("cta_shown") != kw[1]:
            out.append(A(f"on-screen comment word {ctx.script.get('cta_shown')!r} should be {kw[1]!r}"))
    return out


@check
def series_consistency(ctx):
    ser = ctx.script.get("series")
    if not ctx.rules["series"] or not ser:
        return []
    import series
    cur, out = series.get(ser["day"]), []
    if not cur or cur["topic"] != ctx.script.get("topic"):
        out.append(A(f"script topic {ctx.script.get('topic')!r} is not Day {ser['day']}'s topic in series.json"))
    nxt = series.get(ser["day"] + 1)
    if (nxt["topic"] if nxt else None) != ser.get("tomorrow"):
        out.append(A("the end card 'tomorrow' topic does not match series.json"))
    return out


@check
def cover_images(ctx):
    out = []
    for name, size in (("cover_9x16.png", (1080, 1920)), ("cover_4x5.png", (1080, 1350))):
        p = ctx.folder / name
        if not p.exists():
            out.append(A(f"{name} missing"))
            continue
        s = next((s for s in _probe(p).get("streams", [])), {})
        if (s.get("width"), s.get("height")) != size:
            out.append(A(f"{name} is {s.get('width')}x{s.get('height')}, expected {size[0]}x{size[1]}"))
    return out


# ---------------------------------------------------------------- runner + alert
def run_qa(ctx: Context, only: list[str] | None = None) -> dict:
    findings, ran, status = [], [], {}
    for fn in CHECKS:
        if only and fn.__name__ not in only:
            continue
        ran.append(fn.__name__)
        try:
            res = fn(ctx)
        except Exception as exc:  # a check that cannot run is reported, but only a content check can block
            res = [A(f"check crashed: {exc}")]
        if fn.__name__ not in CONTENT:
            res = [W(m) for _, m in res]
        status[fn.__name__] = "FAIL" if any(l == "ALERT" for l, _ in res) else ("WARN" if res else "ok")
        findings += [{"check": fn.__name__, "level": l, "message": m} for l, m in res]
    alerts = [f for f in findings if f["level"] == "ALERT"]
    report = {"verdict": "FAIL" if alerts else "PASS", "profile": ctx.profile, "checks": status,
              "alerts": len(alerts), "warnings": len(findings) - len(alerts), "findings": findings,
              "when": dt.datetime.now().isoformat(timespec="seconds")}
    (ctx.folder / "qa_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def alert(report: dict, name: str, folder: pathlib.Path, notify: bool = True) -> None:
    """Loud console banner, a line in output/ALERTS.log, and a Mac notification, only when something failed."""
    if report["verdict"] == "PASS":
        return
    lines = [f"  [{f['check']}] {f['message']}" for f in report["findings"] if f["level"] == "ALERT"]
    print("\n" + "!" * 64 + f"\n!!  QA ALERT: {name} did NOT pass ({report['alerts']} problem(s))\n" + "!" * 64)
    print("\n".join(lines) + f"\n  details: {folder / 'qa_report.json'}\n")
    log = config.OUT / "ALERTS.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as fh:
        fh.write(f"{report['when']}  {name}\n" + "\n".join(lines) + "\n\n")
    if notify and sys.platform == "darwin" and os.environ.get("VC_NOTIFY"):
        msg = f"{name}: {report['alerts']} QA problem(s). See ALERTS.log".replace('"', "'")
        _run(["osascript", "-e", f'display notification "{msg}" with title "Video QA ALERT"'])


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--profile", choices=sorted(PROFILES))
    a = ap.parse_args()
    folder = pathlib.Path(a.folder)
    script = json.loads((folder / "script.json").read_text(encoding="utf-8"))
    profile = a.profile or (script["type"] if script.get("type") in PROFILES else "reel" if script.get("format") else "teaching")
    audio = next((folder / f"voice.{e}" for e in ("mp3", "wav", "m4a") if (folder / f"voice.{e}").exists()), folder / "voice.mp3")
    wt = json.loads((folder / "word_timings.json").read_text()) if (folder / "word_timings.json").exists() else None
    bounds = timing.scene_bounds(audio, [s["narration"] for s in script["scenes"]], wt)
    rep = run_qa(Context(folder, script, audio, bounds, profile, wt))
    for f in rep["findings"]:
        print(f"{f['level']:5} [{f['check']}] {f['message']}")
    print(f"\nVERDICT: {rep['verdict']}  ({rep['alerts']} alerts, {rep['warnings']} warnings, {len(rep['checks'])} checks)")
    alert(rep, folder.name, folder)
    return 0 if rep["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
