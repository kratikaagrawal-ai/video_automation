"""Teaching visuals drawn as SVG/HTML: price charts, comparison boxes, number tables.

All numbers come from the script (hypothetical examples written by Claude), so a chart for
"support and resistance" is a made-up price path that shows the idea, never real market data.
"""
from __future__ import annotations
import html

GREEN, RED, YELLOW, BLUE = "#22c58b", "#ff5a63", "#ffc83d", "#5aa9ff"
TONE = {"green": GREEN, "red": RED, "yellow": YELLOW, "blue": BLUE}


def chart_svg(spec: dict, width: int = 940, height: int = 800) -> str:
    candles = [c for c in (spec.get("candles") or []) if len(c) == 4]
    line = [float(x) for x in (spec.get("line") or [])]
    levels = [lv for lv in (spec.get("levels") or []) if "value" in lv]
    vol = [float(v) for v in (spec.get("volume") or [])]
    hl = set(spec.get("highlight") or [])
    vals = [x for o, h, l, c in candles for x in (h, l)] + line + [float(lv["value"]) for lv in levels]
    if not vals:
        return ""
    lo, hi = min(vals), max(vals)
    pad = (hi - lo) * 0.16 or 1.0
    lo, hi = lo - pad, hi + pad
    top, plot_h = 14, height * (0.74 if vol else 0.97)

    def Y(v: float) -> float:
        return top + (hi - float(v)) / (hi - lo) * (plot_h - top)

    n = max(len(candles), len(line), len(vol), 1)
    left = 14
    step = (width - 2 * left) / n
    out = []
    for g in range(1, 5):
        y = top + g * (plot_h - top) / 5
        out.append(f'<line x1="0" x2="{width}" y1="{y:.0f}" y2="{y:.0f}" stroke="#fff" stroke-opacity=".07" stroke-width="2"/>')
    for i in sorted(hl):
        x = left + step * (i + .5)
        out.append(f'<rect x="{x - step * .5:.0f}" y="{top}" width="{step:.0f}" height="{plot_h - top:.0f}" rx="10" '
                   f'fill="{YELLOW}" fill-opacity=".12" stroke="{YELLOW}" stroke-width="3" stroke-dasharray="8 6"/>')
    for i, (o, h, l, c) in enumerate(candles):
        x = left + step * (i + .5)
        col = GREEN if c >= o else RED
        w = step * .56
        yb, ye = Y(max(o, c)), Y(min(o, c))
        out.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{Y(h):.1f}" y2="{Y(l):.1f}" stroke="{col}" stroke-width="4"/>'
                   f'<rect x="{x - w / 2:.1f}" y="{yb:.1f}" width="{w:.1f}" height="{max(5, ye - yb):.1f}" rx="3" fill="{col}"/>')
    if line:
        pts = " ".join(f"{left + step * (i + .5):.1f},{Y(v):.1f}" for i, v in enumerate(line))
        out.append(f'<polyline points="{pts}" fill="none" stroke="{BLUE}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>')
    for lv in levels:
        col = TONE.get(lv.get("tone", "yellow"), YELLOW)
        y = Y(lv["value"])
        out.append(f'<line x1="0" x2="{width}" y1="{y:.1f}" y2="{y:.1f}" stroke="{col}" stroke-width="5" stroke-dasharray="14 10"/>'
                   f'<text x="{width - 10}" y="{y - 12:.1f}" text-anchor="end" font-size="40" font-weight="800" fill="{col}" '
                   f'stroke="#0b2247" stroke-width="9" paint-order="stroke">{html.escape(str(lv.get("label", "")))}</text>')
    for nt in (spec.get("notes") or [])[:3]:
        i = int(nt.get("index", 0))
        x = left + step * (i + .5)
        if candles and 0 <= i < len(candles):
            y = Y(candles[i][1]) - 16
        elif line and 0 <= i < len(line):
            y = Y(line[i]) - 22
        else:
            continue
        col = TONE.get(nt.get("tone", "yellow"), YELLOW)
        out.append(f'<text x="{min(max(x, 130), width - 130):.0f}" y="{max(y, 44):.0f}" text-anchor="middle" font-size="38" '
                   f'font-weight="800" fill="{col}" stroke="#0b2247" stroke-width="9" paint-order="stroke">'
                   f'{html.escape(str(nt.get("text", "")))}</text>')
    if vol:
        mx = max(vol) or 1
        for i, v in enumerate(vol):
            x = left + step * (i + .5)
            bh = v / mx * height * 0.2
            col = (GREEN if candles[i][3] >= candles[i][0] else RED) if i < len(candles) else BLUE
            out.append(f'<rect x="{x - step * .28:.1f}" y="{height - 6 - bh:.1f}" width="{step * .56:.1f}" height="{bh:.1f}" '
                       f'rx="3" fill="{col}" opacity=".85"/>')
        out.append(f'<text x="12" y="{height * 0.8:.0f}" font-size="30" fill="#a9bddf">Volume</text>')
    return f'<svg viewBox="0 0 {width} {height}" style="width:100%;height:auto">{"".join(out)}</svg>'


def compare_html(spec: dict) -> str:
    def col(side: dict) -> str:
        tone = side.get("tone", "blue")
        c = TONE.get(tone, BLUE)
        items = "".join(f'<div class="coli">{html.escape(str(i))}</div>' for i in (side.get("items") or [])[:4])
        return (f'<div class="col" style="border-color:{c}"><div class="colh" style="background:{c};'
                f'color:#0b1c36">{html.escape(str(side.get("title", "")))}</div>{items}</div>')
    return f'<div class="cmp">{col(spec.get("left", {}))}{col(spec.get("right", {}))}</div>'


def table_html(spec: dict) -> str:
    head = "".join(f"<th>{html.escape(str(h))}</th>" for h in (spec.get("head") or []))
    rows = "".join("<tr>" + "".join(f"<td>{html.escape(str(c))}</td>" for c in r) + "</tr>"
                   for r in (spec.get("rows") or [])[:6])
    return f'<table class="tbl"><tr>{head}</tr>{rows}</table>'


def anatomy_html(spec: dict) -> str:
    """Big candle with HIGH / OPEN / CLOSE / LOW call-out boxes (like the Day 1 video)."""
    red = (spec or {}).get("tone") == "red"
    col = "#ff5a63" if red else "#33d98a"
    top_name, bot_name = ("OPEN", "CLOSE") if red else ("CLOSE", "OPEN")
    hi, lo = ("HIGH", "सबसे ऊँचा"), ("LOW", "सबसे नीचा")
    lab = {"OPEN": ("OPEN", "खुला भाव"), "CLOSE": ("CLOSE", "बंद भाव")}

    def box(x, y, name, sub, tone):
        stroke = {"g": "#33d98a", "b": "#5aa9ff", "r": "#ff5a63"}[tone]
        return (f'<rect x="{x}" y="{y}" width="250" height="96" rx="18" fill="#0e2a52" stroke="{stroke}" stroke-width="4"/>'
                f'<text x="{x + 125}" y="{y + 42}" text-anchor="middle" font-size="40" font-weight="800" fill="{stroke}">{name}</text>'
                f'<text x="{x + 125}" y="{y + 78}" text-anchor="middle" font-size="30" fill="#cfe0ff">{sub}</text>')
    ln = '<line x1="{a}" y1="{b}" x2="{c}" y2="{d}" stroke="#9fb4d8" stroke-width="3" stroke-dasharray="8 8"/>'
    out = [f'<line x1="470" y1="30" x2="470" y2="650" stroke="{col}" stroke-width="10" stroke-linecap="round"/>',
           f'<rect x="400" y="170" width="140" height="330" rx="14" fill="{col}"/>']
    out.append(ln.format(a=270, b=70, c=470, d=40) + box(20, 22, hi[0], hi[1], "g"))
    out.append(ln.format(a=270, b=210, c=400, d=190) + box(20, 160, *lab[top_name], "b"))
    out.append(ln.format(a=670, b=450, c=540, d=480) + box(670, 400, *lab[bot_name], "b"))
    out.append(ln.format(a=670, b=610, c=470, d=630) + box(670, 560, lo[0], lo[1], "r"))
    return ('<div style="width:100%"><svg viewBox="0 0 940 680" style="width:100%;height:auto;font-family:inherit">'
            + "".join(out) + "</svg></div>")


def icons_html(spec) -> str:
    """A row of icon tiles that show the real things the scene talks about (bank, home, car, rupee, calendar...).
    spec: [{"icon": "🏦", "label": "बैंक"}, ...] (2-4 tiles)."""
    tiles = spec if isinstance(spec, list) else (spec or {}).get("items", [])
    out = []
    for tile in tiles[:4]:
        out.append('<div style="flex:1;background:linear-gradient(150deg,rgba(255,255,255,.14),rgba(255,255,255,.05));'
                   'border:2px solid rgba(255,255,255,.18);border-radius:34px;padding:30px 10px 26px;text-align:center;'
                   'box-shadow:0 22px 50px rgba(0,0,0,.42),inset 0 1px 0 rgba(255,255,255,.28)">'
                   f'<div style="font-size:150px;line-height:1.1;font-family:\'Apple Color Emoji\',\'Noto Color Emoji\',sans-serif">'
                   f'{html.escape(str(tile.get("icon", "")))}</div>'
                   f'<div style="font-size:50px;font-weight:800;margin-top:12px">{html.escape(str(tile.get("label", "")))}</div></div>')
    return f'<div style="display:flex;gap:22px;width:100%">{"".join(out)}</div>'


def _hm(text: str) -> tuple[int, int]:
    h, mi = (str(text).replace(".", ":").split(":") + ["0"])[:2]
    return int(h) % 12, int(mi)


def clock_html(spec: dict) -> str:
    """Analog clock showing a time, an optional green arc for a span of minutes, and a sweeping second hand."""
    import math
    h, mi = _hm((spec or {}).get("time", "3:45"))
    cx = cy = 200
    ang_m, ang_h = mi * 6, (h + mi / 60) * 30

    def pt(a, r):
        return cx + r * math.sin(math.radians(a)), cy - r * math.cos(math.radians(a))
    ticks = "".join(f'<line x1="{pt(i * 30, 150)[0]:.1f}" y1="{pt(i * 30, 150)[1]:.1f}" x2="{pt(i * 30, 172)[0]:.1f}" '
                    f'y2="{pt(i * 30, 172)[1]:.1f}" stroke="#10243f" stroke-width="7" stroke-linecap="round"/>' for i in range(12))
    arc = ""
    if (spec or {}).get("arc"):
        a0, a1 = _hm(spec["arc"][0])[1] * 6, _hm(spec["arc"][1])[1] * 6
        if a1 <= a0:
            a1 += 360
        x0, y0, x1, y1 = *pt(a0, 128), *pt(a1, 128)
        arc = (f'<path d="M{x0:.1f} {y0:.1f} A128 128 0 {1 if a1 - a0 > 180 else 0} 1 {x1:.1f} {y1:.1f}" fill="none" '
               f'stroke="#2ee6a6" stroke-width="22" stroke-linecap="round"/>')
    hx, hy = pt(ang_h, 80)
    mx, my = pt(ang_m, 125)
    return ('<svg viewBox="0 0 400 400" style="width:520px;height:520px;display:block;margin:0 auto;filter:drop-shadow(0 24px 40px rgba(0,0,0,.5))">'
            '<circle cx="200" cy="200" r="192" fill="#ffc83d"/><circle cx="200" cy="200" r="176" fill="#f8fbff"/>'
            f'{arc}{ticks}'
            f'<line x1="200" y1="200" x2="{hx:.1f}" y2="{hy:.1f}" stroke="#10243f" stroke-width="14" stroke-linecap="round"/>'
            f'<line x1="200" y1="200" x2="{mx:.1f}" y2="{my:.1f}" stroke="#10243f" stroke-width="10" stroke-linecap="round"/>'
            '<g style="transform-origin:200px 200px;transform:rotate(calc(var(--z,0) * 540deg))">'
            '<line x1="200" y1="226" x2="200" y2="52" stroke="#ff5a63" stroke-width="5" stroke-linecap="round"/></g>'
            '<circle cx="200" cy="200" r="13" fill="#10243f"/></svg>')


def crowd_html(spec: dict, z: float = 1.0) -> str:
    """Ten people icons that fill with colour up to a percentage while the number counts up (driven by scene progress z)."""
    pct = float((spec or {}).get("percent", 50))
    tone = {"red": "#ff4d57", "green": "#2ee6a6", "yellow": "#ffc83d"}.get((spec or {}).get("tone", "red"), "#ff4d57")
    k = min(1.0, max(0.0, z) * 2.4)
    full = pct / 10.0 * k
    people = []
    for i in range(10):
        on = i + 1 <= full + 1e-9
        col = tone if on else "#7e8db3"
        people.append(f'<svg viewBox="0 0 60 100" style="width:150px;height:250px"><circle cx="30" cy="22" r="18" fill="{col}"/>'
                      f'<path d="M6 98 V62 Q6 42 30 42 Q54 42 54 62 V98 Z" fill="{col}"/></svg>')
    grid = "".join(f'<div style="display:flex;gap:18px;justify-content:center">{"".join(people[r * 5:(r + 1) * 5])}</div>' for r in range(2))
    lab = html.escape(str((spec or {}).get("label", "")))
    cap = html.escape(str((spec or {}).get("caption", "")))
    return (f'<div style="display:flex;flex-direction:column;gap:14px;align-items:center;width:100%">{grid}'
            f'<div style="font-size:44px;color:#cfe0ff;font-weight:700;margin-top:6px">{lab}</div>'
            f'<div style="font-size:150px;font-weight:800;line-height:1;color:{tone};text-shadow:0 0 50px {tone}66">{pct * k:.1f}%</div>'
            f'<div style="font-size:48px;font-weight:800">{cap}</div></div>')


def phone_html(spec: dict, z: float = 1.0, scale: float = 1.0) -> str:
    """A trading phone: price line going up or down with BUY / SELL buttons, and small chips drifting beside it."""
    up = (spec or {}).get("trend", "up") == "up"
    col = "#2ee6a6" if up else "#ff4d57"
    pts = "30,150 70,120 100,138 140,80 180,100 215,40" if up else "30,40 70,70 100,52 140,110 180,96 215,160"
    ex, ey = (215, 40) if up else (215, 160)
    chips = []
    for i, c in enumerate((spec or {}).get("chips", [])[:5]):
        tone = "#1fa971" if str(c).upper().startswith("BUY") else "#e2303c"
        chips.append(f'<span style="background:{tone};color:#fff;font-weight:800;font-size:38px;padding:6px 26px;border-radius:40px;'
                     f'margin:6px;display:inline-block;opacity:{min(1, max(0.0, z * 3 - i * .25)):.2f}">{html.escape(str(c))}</span>')
    return (f'<div style="text-align:center"><svg viewBox="0 0 250 400" style="width:{int(340 * scale)}px;height:{int(544 * scale)}px;filter:drop-shadow(0 22px 40px rgba(0,0,0,.5))">'
            '<rect x="6" y="6" width="238" height="388" rx="34" fill="#0b1630" stroke="#2a3a63" stroke-width="5"/>'
            f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round" transform="translate(0,40)"/>'
            f'<circle cx="{ex}" cy="{ey + 40}" r="9" fill="{col}"/>'
            '<rect x="30" y="320" width="80" height="34" rx="17" fill="#2ee6a6"/><rect x="140" y="320" width="80" height="34" rx="17" fill="#ff4d57"/></svg>'
            f'<div>{"".join(chips)}</div></div>')
