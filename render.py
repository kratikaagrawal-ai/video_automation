"""Step 6: build the video, AFTER the voice-over exists.

The audio decides everything: timing.py finds where each scene starts and ends in the voice-over,
and this file draws each scene as a web page (Chromium shapes Hindi text correctly), screenshots
it in a few reveal steps with a quick pop-in animation, and lets ffmpeg time the stills to the voice.

Style follows the Salary Aayi reel: dark navy chart background, MySamriddhi logo top-right,
cartoon mascot with moods, phone notification card, calendar, big red number, comment box with
"Post", Share and Follow buttons with a bell, Hindi disclaimer at the bottom. Follow and share
nudges also pop up mid-video to win the follow.
"""
from __future__ import annotations
import base64
import html
import json
import pathlib
import random
import re
import subprocess

import config
import logo
import mascot
import visuals

# ---------------------------------------------------------------- small drawings
def bell(size: int = 90, color: str = "#ffc83d") -> str:
    return (f'<svg viewBox="0 0 24 24" width="{size}" height="{size}"><path fill="{color}" d="M12 2a1.5 1.5 0 0 0-1.5 '
            f'1.5v.7A6.5 6.5 0 0 0 5.5 10.5V15l-2 3v1h17v-1l-2-3v-4.5a6.5 6.5 0 0 0-5-6.3v-.7A1.5 1.5 0 0 0 12 2zm-2.5 '
            f'18a2.5 2.5 0 0 0 5 0z"/></svg>')


def share_icon(size: int = 56) -> str:
    return (f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" fill="none" stroke="#fff" stroke-width="2" '
            f'stroke-linecap="round"><circle cx="6" cy="12" r="2.6" fill="#fff"/><circle cx="18" cy="5.5" r="2.6" fill="#fff"/>'
            f'<circle cx="18" cy="18.5" r="2.6" fill="#fff"/><path d="M8.3 10.8L15.7 6.7M8.3 13.2l7.4 4.1"/></svg>')


def save_icon(size: int = 56) -> str:
    return (f'<svg viewBox="0 0 24 24" width="{size}" height="{size}" fill="none" stroke="#fff" stroke-width="2.2" '
            f'stroke-linejoin="round"><path d="M6 3h12v18l-6-4.5L6 21z"/></svg>')


def _chart_bg() -> str:
    rnd = random.Random(7)
    parts = []
    for i in range(22):
        x = 30 + i * 48
        y = rnd.randint(250, 1500)
        h = rnd.randint(50, 190)
        col = "#22c58b" if rnd.random() > .5 else "#e5484d"
        parts.append(f'<line x1="{x + 10}" y1="{y - 35}" x2="{x + 10}" y2="{y + h + 35}" stroke="{col}" stroke-width="3"/>'
                     f'<rect x="{x}" y="{y}" width="20" height="{h}" fill="{col}"/>')
    return (f'<svg class="chart" viewBox="0 0 1080 1920" width="1080" height="1920">{"".join(parts)}</svg>')


from theme import CSS, FIT_JS  # noqa: E402


def _fmt(text: str) -> str:
    return re.sub(r"\*\*(.+?)\*\*", r'<span class="hl">\1</span>', html.escape(text or ""))


def _logo(big: bool = False) -> str:
    path = logo.prepare()
    cls = "logo big" if big else "logo"
    if path:
        b64 = base64.b64encode(path.read_bytes()).decode()
        return f'<img class="{cls}" src="data:image/png;base64,{b64}">'
    return f'<div class="brandtxt">{html.escape(config.BRAND)}</div>'


def reveal_count(scene: dict) -> int:
    return 2 if scene["kind"] == "cta" else len(scene.get("items", []))


def _parts(scene: dict, meta: dict) -> list[tuple[int, str, str]]:
    """(stage, css class, inner html). A part shows once the scene has reached its stage."""
    kind, items = scene["kind"], scene.get("items", [])
    P: list[tuple[int, str, str]] = []
    k = reveal_count(scene)
    if kind == "end":
        P.append((0, "ring", _logo(big=True)))
        P.append((0, "rule", ""))
        if scene.get("tagline"):
            P.append((0, "tagline", _fmt(scene["tagline"])))
        if meta.get("cta_shown"):
            P.append((0, "kwpill", f'Comment <b>&ldquo;{html.escape(meta["cta_shown"])}&rdquo;</b>'))
        P.append((0, "followrow", f'<div class="follow">Follow करें</div>{bell(120)}'))
        P.append((0, "row", f'<div class="sharepill">{share_icon()}<span>Share</span></div>'
                            f'<div class="savepill">{save_icon()}<span>Save</span></div>'))
        if scene.get("title"):
            P.append((0, "done", _fmt(scene["title"])))
        if scene.get("subtitle"):
            P.append((0, "tmr", f'<div><small>कल का सबक</small><b>{_fmt(scene["subtitle"])}</b></div><div class="go">→</div>'))
        return P
    if kind == "cta":
        P.append((0, "heading", _fmt(scene["title"])))
        if meta.get("cta_shown"):
            P.append((0, "yel", "Comment करें"))
            kw = meta["cta_shown"]
            typed = kw[:int(len(kw) * min(1.0, meta.get("z", 1.0) * 3.2) + 0.999)] if meta.get("z", 1.0) < 1 else kw
            box = (f'<div class="ckw">{html.escape(typed)}<span class="caret"></span></div>' if typed
                   else '<div class="ckw ph">Add a comment...</div>')
            P.append((0, "cbox", f'<div class="avatar"></div>{box}<div class="post">Post</div>'))
        P.append((1, "row", f'<div class="sharepill">{share_icon()}<span>Share करें</span></div>'
                            f'<div class="savepill">{save_icon()}<span>Save</span></div>'))
        if items:
            P.append((1, "sub", _fmt(items[0])))
        P.append((2, "followrow", f'<div class="follow">+ Follow</div>{bell(120)}'))
        return P

    n = scene.get("notification")
    if n:
        P.append((0, "notif", f'<div class="bellc">{bell(52)}</div><div><div class="nt">{_fmt(n.get("title", ""))}</div>'
                              f'<div class="ns">{_fmt(n.get("sub", ""))}</div></div>'))
    c = scene.get("calendar")
    if c:
        P.append((0, "cal", f'<div class="calh">{_fmt(c.get("header", ""))}</div><div class="cald">{_fmt(str(c.get("day", "")))}</div>'))
    if kind == "hook":
        P.append((0, "hook", _fmt(scene["title"])))
    else:
        P.append((0, "title", _fmt(scene["title"])))
    if scene.get("chart"):
        P.append((0, "chartbox", visuals.chart_svg(scene["chart"], height=640 if items else 800)))
    pf = scene.get("proof")
    if pf and pf.get("image") and pathlib.Path(pf["image"]).exists():
        fx, fy = (pf.get("focus") or [0.5, 0.5])[:2]
        b64 = base64.b64encode(pathlib.Path(pf["image"]).read_bytes()).decode()
        ext = "jpeg" if str(pf["image"]).lower().endswith(("jpg", "jpeg")) else "png"
        ptr = ('<svg viewBox="0 0 24 24" class="ptr" style="left:calc(({fx} + .28 * (1 - var(--z,0))) * 100%);'
               'top:calc(({fy} + .22 * (1 - var(--z,0))) * 100%)"><path d="M5 3l14 8-6 1.8L16 20l-3 1.2-3-7.2L5 18z" '
               'fill="#fff" stroke="#10243f" stroke-width="1.2"/></svg>').format(fx=fx, fy=fy)
        P.append((0, "", f'<div class="proof"><div class="pimg" style="transform-origin:{fx*100:.0f}% {fy*100:.0f}%">'
                         f'<img src="data:image/{ext};base64,{b64}"></div>'
                         f'<div class="ring" style="left:{fx*100:.0f}%;top:{fy*100:.0f}%"></div>{ptr}'
                         f'<div class="plabel">{_fmt(pf.get("label", ""))}</div></div>'))
    ch = scene.get("character")
    z = meta.get("z", 1.0)
    if scene.get("clock"):
        P.append((0, "", visuals.clock_html(scene["clock"])))
    if scene.get("crowd"):
        P.append((0, "", visuals.crowd_html(scene["crowd"], z)))
    if ch and scene.get("phone"):  # the person and the phone side by side
        P.append((0, "pair", f'<div>{mascot.svg_story(ch.get("mood"), 400, ch.get("prop"))}</div>'
                             f'<div>{visuals.phone_html(scene["phone"], z)}</div>'))
        ch = None
    elif scene.get("phone"):
        P.append((0, "", visuals.phone_html(scene["phone"], z, 1.25)))
    if ch:
        P.append((0, "mascot", mascot.svg_story(ch.get("mood"), 470, ch.get("prop"))))
    if scene.get("icons"):
        P.append((0, "", visuals.icons_html(scene["icons"])))
    if scene.get("anatomy"):
        P.append((0, "", visuals.anatomy_html(scene["anatomy"])))
    if scene.get("compare"):
        P.append((0, "", visuals.compare_html(scene["compare"])))
    if scene.get("table"):
        P.append((0, "", visuals.table_html(scene["table"])))
    b = scene.get("big")
    if b:
        tone = b.get("tone", "red") if b.get("tone") in ("red", "green", "yellow") else "red"
        P.append((0, "", f'<div class="bigpill t-{tone}">{_fmt(str(b.get("value", "")))}</div>'
                         f'<div class="biglabel">{_fmt(b.get("label", ""))}</div>'))
    for i, it in enumerate(items):
        if kind in ("steps", "flow") and i > 0:
            P.append((i + 1, "arrow", "↓"))
        if kind == "flow":
            P.append((i + 1, "fbox" + (" last" if i == len(items) - 1 else ""), _fmt(it)))
        else:
            P.append((i + 1, "card", f'<div class="num">{i + 1}</div><div>{_fmt(it)}</div>'))
    if scene.get("caption"):
        tone = scene.get("caption_tone") if scene.get("caption_tone") in ("green", "grey", "red", "yellow") else "green"
        P.append((k, f"capill c-{tone}", _fmt(scene["caption"])))
    return P


def _cap_html(chunk: list, wi: int) -> str:
    words = " ".join(f'<span class="{"on" if j == wi else ""}">{html.escape(w)}</span>' for j, (w, _, _) in enumerate(chunk))
    return f'<div class="cap"><div>{words}</div></div>'


def scene_html(scene: dict, shown: int, meta: dict, p: float = 1.0, entering: bool = False,
               nudge: str | None = None, idx: int = -1, cap: tuple | None = None, z: float = 0.0) -> str:
    body = []
    meta = dict(meta, z=z)
    for stage, cls, inner in _parts(scene, meta):
        if stage > shown:
            continue
        pop = " pop" if entering and shown > 0 and stage == shown else ""
        body.append(f'<div class="{(cls + pop).strip()}">{inner}</div>')
    main_cls = "main" + (" warn" if scene["kind"] == "warning" else "") + (" endc" if scene["kind"] == "end" else "") + (" pop" if entering and shown == 0 else "")
    tag = (f'<div class="badge"><b>ZERO → 100</b><small>{html.escape(meta["tag"])}</small></div>'
           if meta.get("tag") else
           (f'<div class="ribbon">{html.escape(meta["label"])}</div>' if meta.get("label") else "<div></div>"))
    nud = ""
    if nudge == "follow":
        nud = f'<div class="nudge"><div class="follow">+ Follow</div>{bell(100)}</div>'
    elif nudge == "share":
        nud = f'<div class="nudge"><div class="sharepill">{share_icon()}<span>Share करें</span></div></div>'
    n = meta.get("nscenes", 0)
    prog = ""
    if n:
        prog = '<div class="prog">' + "".join(
            f'<i class="{"d" if (idx < 0 or j < idx) else ("c" if j == idx else "")}"></i>' for j in range(n)) + "</div>"
    caphtml = ""
    if cap and not nudge and scene["kind"] != "end":
        caphtml = _cap_html(meta["chunks"][idx][cap[0]], cap[1])
    ent = " ent" if (entering and shown == 0) else ""
    wipe = '<div class="wipe"></div>' if (entering and shown == 0 and idx > 0 and p < 0.99) else ""
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head>'
            f'<body class="{(ent + (" safe" if meta.get("safe") else "")).strip()}" '
            f'style="--p:{p};--z:{z:.3f};--accent:{meta.get("accent", "#ffc83d")}">'
            f'<div class="glow g1"></div><div class="glow g2"></div><div class="glow g3"></div><div class="glow g4"></div>'
            f'<div class="top">{tag}{_logo()}</div>{prog}'
            f'<div class="{main_cls}">{"".join(body)}</div>{nud}{caphtml}{wipe}'
            f'<div class="foot">{html.escape(meta.get("disclaimer") or config.DISCLAIMER_HI)}</div></body></html>')


def _end_scene(script: dict) -> dict:
    ser = script.get("series")
    if ser:
        title = f'Day {ser["day"]}/{ser["of"]} ✓'
        sub = ser["tomorrow"] if ser.get("tomorrow") else ""
    else:
        title, sub = "", ""
    return {"kind": "end", "title": title, "subtitle": sub, "items": [], "tagline": script.get("tagline", "")}


def _segments(script: dict, bounds: list[tuple[float, float]]) -> list[dict]:
    segs = []
    for i, (scene, (a, b)) in enumerate(zip(script["scenes"], bounds)):
        k = reveal_count(scene)
        starts = [a + (b - a) * 0.85 * j / (k + 1) for j in range(k + 1)]
        ends = starts[1:] + [b]
        for j in range(k + 1):
            segs.append({"scene": i, "shown": j, "a": starts[j], "b": ends[j]})
    return segs


def _chunks(script: dict, bounds: list[tuple[float, float]]) -> list[list[list[tuple[str, float, float]]]]:
    """Per scene: caption chunks of up to 4 words, each word (text, start, end), timed across the scene's audio."""
    out = []
    for scene, (a, b) in zip(script["scenes"], bounds):
        words = re.sub(r"\[[^\]]*\]", " ", scene.get("narration", "")).split()
        if not words:
            out.append([])
            continue
        real = (script.get("_word_times") or {}).get(str(len(out)))
        if real and len(real) == len(words):  # exact timings from ElevenLabs
            timed = [(w, float(t0), float(t1)) for w, (t0, t1) in zip(words, real)]
            chunks, cur = [], []
            for item in timed:
                cur.append(item)
                if len(cur) >= 4 or sum(len(x[0]) for x in cur) >= 26 or item[0][-1] in ",।.?!":
                    chunks.append(cur)
                    cur = []
            if cur:
                chunks.append(cur)
            out.append(chunks)
            continue
        wts = [len(w) + 2 + (6 if w[-1] in ",।.?!" else 0) for w in words]
        end = b - min(0.35, (b - a) * 0.1)
        span, tot, t, timed = max(0.5, end - a), float(sum(wts)), a, []
        for w, wt in zip(words, wts):
            d = span * wt / tot
            timed.append((w, t, t + d))
            t += d
        chunks, cur = [], []
        for item in timed:
            cur.append(item)
            if len(cur) >= 4 or sum(len(x[0]) for x in cur) >= 26 or item[0][-1] in ",।.?!":
                chunks.append(cur)
                cur = []
        if cur:
            chunks.append(cur)
        out.append(chunks)
    return out


def _cap_state(chunks: list, t: float) -> tuple[int, int] | None:
    if not chunks:
        return None
    ci = 0
    for k, ch in enumerate(chunks):
        if ch[0][1] <= t + 1e-6:
            ci = k
    wi = 0
    for j, (_, t0, _) in enumerate(chunks[ci]):
        if t0 <= t + 1e-6:
            wi = j
    return ci, wi


def _nudge_windows(total: float) -> list[tuple[float, float, str]]:
    if total < 20:
        return []
    return [(0.36 * total, 0.36 * total + 2.4, "follow"), (0.70 * total, 0.70 * total + 2.4, "share")]


def fingerprint(script: dict, audio: pathlib.Path) -> dict:
    import hashlib
    text = [[sc.get("kind"), sc.get("title", ""), sc.get("items", []), sc.get("narration", "")] for sc in script["scenes"]]
    return {"script": hashlib.sha256(json.dumps(text, ensure_ascii=False, sort_keys=True).encode()).hexdigest(),
            "audio": hashlib.sha256(pathlib.Path(audio).read_bytes()).hexdigest(), "scenes": len(script["scenes"])}


def render_video(script: dict, bounds: list[tuple[float, float]], audio: pathlib.Path,
                 folder: pathlib.Path) -> dict:
    from playwright.sync_api import sync_playwright
    meta = {"tag": f'DAY {script["series"]["day"]} / {script["series"]["of"]}' if script.get("series") else "",
            "cta_shown": script["cta_shown"], "nscenes": len(script["scenes"]),
            "chunks": _chunks(script, bounds),
            "label": (script.get("theme") or {}).get("label") or {"news": "BREAKING • NEWS", "trending": "TRENDING NOW",
                                                                  "teaching": "LEARN"}.get(script.get("type"), ""),
            "accent": (script.get("theme") or {}).get("accent", "#ffc83d"), "safe": bool(script.get("safe")),
            "disclaimer": " • ".join(x for x in (script.get("disclaimer"), script.get("ra_line")) if x)}
    frames = folder / "frames"
    frames.mkdir(exist_ok=True)
    total_audio = bounds[-1][1]
    windows = _nudge_windows(total_audio)
    timeline: list[tuple[pathlib.Path, float]] = []
    cache: dict[tuple, pathlib.Path] = {}
    anim_dt = 1.5 / config.FPS

    with sync_playwright() as pw:
        try:
            browser = pw.chromium.launch()
        except Exception:
            # Playwright's own browser is not installed: use the Google Chrome already on this computer.
            browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": config.W, "height": config.H})

        def shot(scene, i, shown, p=1.0, entering=False, nudge=None, name=None, clip=None, cap=None, z=0.0) -> pathlib.Path:
            key = (i, shown, p, entering, nudge, name, cap, round(z, 2))
            if key in cache:
                return cache[key]
            page.set_content(scene_html(scene, shown, meta, p, entering, nudge, i, cap, z))
            page.evaluate("document.fonts.ready")
            page.evaluate(FIT_JS)
            cs = (f"_c{cap[0]}w{cap[1]}" if cap else "") + (f"_z{int(z * 100)}" if z else "")
            path = frames / (name or f"s{i + 1}_{shown}_{nudge or 'n'}_{int(p * 100)}{cs}.jpg")
            if path.suffix == ".png":
                page.screenshot(path=str(path), clip=clip)
            else:
                page.screenshot(path=str(path), clip=clip, type="jpeg", quality=96)
            cache[key] = path
            return path

        scenes = script["scenes"]
        for seg in _segments(script, bounds):
            scene, i, shown = scenes[seg["scene"]], seg["scene"], seg["shown"]
            wt = {w[1] for ch in meta["chunks"][i] for w in ch if seg["a"] < w[1] < seg["b"]}
            has_proof = bool((scene.get("proof") or {}).get("image"))
            pz = {seg["a"] + 0.5 * k for k in range(1, int((seg["b"] - seg["a"]) / 0.5) + 1)
                  if seg["a"] < seg["a"] + 0.5 * k < seg["b"]} if has_proof else set()
            cuts = sorted({seg["a"], seg["b"]} | wt | pz
                          | {t for w in windows for t in (w[0], w[1]) if seg["a"] < t < seg["b"]})
            for s, e in zip(cuts, cuts[1:]):
                if e - s < 0.08:  # too short for its own frame: give the time to the previous frame, never drop it
                    if timeline:
                        timeline[-1] = (timeline[-1][0], timeline[-1][1] + (e - s))
                    continue
                nud = next((w[2] for w in windows if w[0] <= s < w[1]), None)
                cap = _cap_state(meta["chunks"][i], s)
                dur = e - s
                sa, sb = bounds[i]
                z = min(1.0, max(0.0, (s - sa) / max(0.5, sb - sa)))
                if s == seg["a"] and not nud and dur > 0.8 and not (i == 0 and shown == 0):  # smooth slide-in at the start of each reveal
                    ps = (0.1, 0.28, 0.48, 0.68, 0.85, 0.95)
                    for p in ps:
                        timeline.append((shot(scene, i, shown, p, True, cap=cap, z=z), anim_dt))
                    dur -= len(ps) * anim_dt
                timeline.append((shot(scene, i, shown, 1.0, False, nud, cap=cap, z=z), max(0.034, dur)))

        first = scenes[0]
        shot(first, 0, reveal_count(first), name="cover_9x16.png")
        shot(first, 0, reveal_count(first), name="cover_4x5.png",
             clip={"x": 0, "y": 285, "width": 1080, "height": 1350})
        end = _end_scene(script)
        end_len = float(script.get("end_seconds", config.END_CARD_SECONDS))
        eps = (0.12, 0.35, 0.6, 0.82, 0.95)
        for k, pv in enumerate(eps):
            timeline.append((shot(end, 99, 0, pv, True, name=f"end_{k}.jpg", z=pv * 0.3), anim_dt))
        timeline.append((shot(end, 99, 0, 1.0, False, name="end.jpg", z=0.35), end_len - len(eps) * anim_dt))
        browser.close()

    lst = folder / "timeline.txt"
    lines = []
    for path, dur in timeline:
        lines += [f"file '{path.as_posix()}'", f"duration {dur:.3f}"]
    lines.append(f"file '{timeline[-1][0].as_posix()}'")
    lst.write_text("\n".join(lines), encoding="utf-8")

    total = sum(d for _, d in timeline)
    out = folder / "video.mp4"
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(audio),
        "-filter_complex",
        f"[0:v]fps={config.FPS},scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p[v];"
        f"[1:a]highpass=f=70,acompressor=threshold=-20dB:ratio=3:attack=8:release=120,"
        f"loudnorm=I=-15:TP=-1.5:LRA=9,aresample=48000,apad[a]",
        "-map", "[v]", "-map", "[a]", "-t", f"{total:.3f}", "-c:v", "libx264", "-preset", "medium",
        "-crf", "17", "-profile:v", "high", "-colorspace", "bt709", "-color_primaries", "bt709",
        "-color_trc", "bt709", "-color_range", "tv", "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", str(out)], check=True)
    (folder / "render_manifest.json").write_text(json.dumps(fingerprint(script, audio)), encoding="utf-8")
    for name in ("cover_9x16.png", "cover_4x5.png"):
        (folder / name).write_bytes((frames / name).read_bytes())
    return {"video": str(out), "seconds": round(total, 1)}
