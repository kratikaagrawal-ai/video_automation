"""A friendly cartoon boy drawn in SVG, with moods. Original artwork, no image files needed."""
from __future__ import annotations

SKIN, HAIR = "#f1b48a", "#3b2416"
MOODS = ("happy", "excited", "worried", "sad", "calm", "serious")
SHIRTS = {"happy": "#2f7df6", "excited": "#2f7df6", "worried": "#7a62c9", "sad": "#7a62c9",
          "calm": "#1fa971", "serious": "#1fa971"}

_BROW = f'stroke="{HAIR}" stroke-width="7" stroke-linecap="round" fill="none"'
_LINE = 'stroke="#7a2e1d" stroke-width="5" stroke-linecap="round" fill="none"'


def svg_boy(mood: str = "happy", width: int = 340, prop: str | None = None) -> str:
    mood = mood if mood in MOODS else "calm"
    shirt = SHIRTS[mood]
    if mood in ("worried", "sad"):
        brows = (f'<path d="M100 108 L134 94" {_BROW}/><path d="M200 108 L166 94" {_BROW}/>')
    elif mood == "serious":
        brows = (f'<path d="M100 96 L134 106" {_BROW}/><path d="M200 96 L166 106" {_BROW}/>')
    elif mood == "excited":
        brows = (f'<path d="M102 90 Q118 80 136 90" {_BROW}/><path d="M164 90 Q182 80 198 90" {_BROW}/>')
    else:
        brows = (f'<path d="M102 100 Q118 92 136 100" {_BROW}/><path d="M164 100 Q182 92 198 100" {_BROW}/>')

    extra = ""
    if mood == "happy":
        mouth = ('<path d="M116 156 Q150 208 184 156 Z" fill="#7a1f17"/>'
                 '<path d="M122 157 Q150 169 178 157 L176 165 Q150 177 124 165 Z" fill="#fff"/>'
                 '<ellipse cx="150" cy="186" rx="14" ry="7" fill="#e0555f"/>')
        extra = '<circle cx="98" cy="160" r="12" fill="#f08a8a" opacity=".4"/><circle cx="202" cy="160" r="12" fill="#f08a8a" opacity=".4"/>'
    elif mood == "excited":
        mouth = ('<ellipse cx="150" cy="170" rx="24" ry="24" fill="#7a1f17"/>'
                 '<ellipse cx="150" cy="184" rx="14" ry="8" fill="#e0555f"/>')
        extra = '<circle cx="98" cy="160" r="12" fill="#f08a8a" opacity=".4"/><circle cx="202" cy="160" r="12" fill="#f08a8a" opacity=".4"/>'
    elif mood == "worried":
        mouth = f'<path d="M124 174 Q137 162 150 174 T176 174" {_LINE}/>'
        extra = '<path d="M226 70 Q238 96 226 104 Q214 96 226 70Z" fill="#6ec6ff"/>'
    elif mood == "sad":
        mouth = f'<path d="M122 180 Q150 156 178 180" {_LINE}/>'
        extra = '<path d="M112 150 Q120 166 112 172 Q104 166 112 150Z" fill="#6ec6ff"/>'
    elif mood == "serious":
        mouth = f'<path d="M128 172 L172 172" {_LINE}/>'
    else:
        mouth = f'<path d="M124 164 Q150 186 176 164" {_LINE}/>'

    eyes = ('<ellipse cx="118" cy="128" rx="15" ry="18" fill="#fff"/><ellipse cx="182" cy="128" rx="15" ry="18" fill="#fff"/>'
            '<circle cx="120" cy="131" r="8" fill="#2a1a12"/><circle cx="184" cy="131" r="8" fill="#2a1a12"/>'
            '<circle cx="123" cy="127" r="3" fill="#fff"/><circle cx="187" cy="127" r="3" fill="#fff"/>')
    props = ""
    if prop == "book":  # eyes closed, calm, reading
        eyes = (f'<path d="M100 132 Q118 148 136 132" stroke="#2a1a12" stroke-width="6" fill="none" stroke-linecap="round"/>'
                f'<path d="M164 132 Q182 148 200 132" stroke="#2a1a12" stroke-width="6" fill="none" stroke-linecap="round"/>')
        props = ('<path d="M62 268 L150 288 L238 268 L238 346 L150 366 L62 346 Z" fill="#f4f7ff" stroke="#c7d3ec" stroke-width="3"/>'
                 '<path d="M150 288 L150 366" stroke="#c7d3ec" stroke-width="3"/>'
                 '<path d="M82 292 L136 304 M82 310 L136 322 M82 328 L136 340 M164 304 L218 292 M164 322 L218 310 M164 340 L218 328" '
                 'stroke="#9fb0d4" stroke-width="5" stroke-linecap="round"/>'
                 f'<circle cx="62" cy="330" r="15" fill="{SKIN}"/><circle cx="238" cy="330" r="15" fill="{SKIN}"/>')
    elif prop == "rupees":
        props = "".join(f'<text x="{x}" y="{y}" font-size="{sz}" font-weight="800" fill="#ffc83d" opacity=".9" '
                        f'font-family="sans-serif">&#8377;</text>' for x, y, sz in
                        ((14, 110, 40), (252, 80, 46), (22, 250, 34), (262, 236, 38), (140, 320, 36)))
    body = (f'<path d="M30 360 C30 272 86 238 150 238 C214 238 270 272 270 360 Z" fill="{shirt}"/>'
            f'<rect x="126" y="196" width="48" height="56" rx="12" fill="#e29d72"/>'
            f'<path d="M118 240 L150 290 L182 240 Z" fill="{SKIN}"/>')
    head = (f'<circle cx="64" cy="128" r="15" fill="{SKIN}"/><circle cx="236" cy="128" r="15" fill="{SKIN}"/>'
            f'<circle cx="150" cy="124" r="88" fill="{SKIN}"/>'
            f'<path d="M62 118 C54 40 118 18 160 24 C218 24 248 62 238 118 C224 84 192 72 150 74 C108 74 78 88 62 118Z" fill="{HAIR}"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 360" width="{width}" '
            f'height="{int(width * 1.2)}" style="overflow:visible">{body}{head}{eyes}{brows}{mouth}{extra}{props}</svg>')


BODY = {"happy": "#33d98a", "excited": "#33d98a", "calm": "#33d98a", "serious": "#ffc83d",
        "worried": "#ffb84d", "sad": "#ff6b74"}


def svg(mood: str = "happy", width: int = 340) -> str:
    """Candle Buddy: a friendly candlestick character (original artwork) with moods."""
    mood = mood if mood in MOODS else "calm"
    c = BODY[mood]
    ink = "#0b1b36"
    up = mood in ("happy", "excited")
    if up:
        arms = (f'<path d="M52 150 Q22 130 20 92" stroke="{c}" stroke-width="12" fill="none" stroke-linecap="round"/>'
                f'<path d="M148 150 Q178 130 180 92" stroke="{c}" stroke-width="12" fill="none" stroke-linecap="round"/>'
                f'<circle cx="20" cy="90" r="11" fill="{c}"/><circle cx="180" cy="90" r="11" fill="{c}"/>')
    else:
        arms = (f'<path d="M52 160 Q24 180 28 214" stroke="{c}" stroke-width="12" fill="none" stroke-linecap="round"/>'
                f'<path d="M148 160 Q176 180 172 214" stroke="{c}" stroke-width="12" fill="none" stroke-linecap="round"/>'
                f'<circle cx="28" cy="216" r="11" fill="{c}"/><circle cx="172" cy="216" r="11" fill="{c}"/>')
    r = 17 if mood == "excited" else 14
    eyes = (f'<circle cx="80" cy="128" r="{r}" fill="#fff"/><circle cx="120" cy="128" r="{r}" fill="#fff"/>'
            f'<circle cx="82" cy="130" r="7" fill="{ink}"/><circle cx="122" cy="130" r="7" fill="{ink}"/>')
    if mood == "calm":
        eyes = (f'<path d="M66 130 Q80 114 94 130" stroke="{ink}" stroke-width="6" fill="none" stroke-linecap="round"/>'
                f'<path d="M106 130 Q120 114 134 130" stroke="{ink}" stroke-width="6" fill="none" stroke-linecap="round"/>')
    brows = ""
    if mood in ("worried", "sad"):
        brows = (f'<path d="M64 104 L94 96" stroke="{ink}" stroke-width="6" stroke-linecap="round"/>'
                 f'<path d="M136 104 L106 96" stroke="{ink}" stroke-width="6" stroke-linecap="round"/>')
    elif mood == "serious":
        brows = (f'<path d="M64 98 L94 110" stroke="{ink}" stroke-width="7" stroke-linecap="round"/>'
                 f'<path d="M136 98 L106 110" stroke="{ink}" stroke-width="7" stroke-linecap="round"/>')
    if mood == "excited":
        mouth = f'<ellipse cx="100" cy="176" rx="15" ry="19" fill="{ink}"/><ellipse cx="100" cy="184" rx="9" ry="8" fill="#e0555f"/>'
    elif mood == "happy":
        mouth = f'<path d="M78 164 Q100 196 122 164 Z" fill="{ink}"/>'
    elif mood == "calm":
        mouth = f'<path d="M82 170 Q100 184 118 170" stroke="{ink}" stroke-width="6" fill="none" stroke-linecap="round"/>'
    elif mood == "serious":
        mouth = f'<path d="M84 176 L116 176" stroke="{ink}" stroke-width="7" stroke-linecap="round"/>'
    elif mood == "worried":
        mouth = f'<path d="M82 180 Q91 170 100 180 Q109 190 118 180" stroke="{ink}" stroke-width="6" fill="none" stroke-linecap="round"/>'
    else:
        mouth = f'<path d="M82 184 Q100 166 118 184" stroke="{ink}" stroke-width="6" fill="none" stroke-linecap="round"/>'
    extra = ""
    if mood == "sad":
        extra = '<path d="M72 150 Q66 164 72 170 Q78 164 72 150Z" fill="#7ec8ff"/>'
    if mood == "worried":
        extra = '<path d="M150 98 Q143 112 150 120 Q157 112 150 98Z" fill="#7ec8ff"/>'
    h = int(width * 1.5)
    return (f'<svg viewBox="0 0 200 300" width="{width}" height="{h}" style="overflow:visible">'
            f'<circle cx="100" cy="150" r="118" fill="{c}" opacity=".10"/>'
            f'<line x1="100" y1="8" x2="100" y2="62" stroke="{c}" stroke-width="9" stroke-linecap="round"/>'
            f'<line x1="100" y1="236" x2="100" y2="292" stroke="{c}" stroke-width="9" stroke-linecap="round"/>'
            f'{arms}'
            f'<rect x="44" y="62" width="112" height="176" rx="30" fill="{c}"/>'
            f'<rect x="54" y="72" width="16" height="150" rx="8" fill="#fff" opacity=".22"/>'
            f'{eyes}{brows}{mouth}{extra}</svg>')


def svg_story(mood: str = "calm", width: int = 440, prop: str | None = None) -> str:
    """The story's main person (a friendly cartoon boy, original artwork): same person in every scene, only the mood changes."""
    return svg_boy(mood, width, prop if prop in ("book", "rupees") else None)
