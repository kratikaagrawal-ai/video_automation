"""Central settings. Secrets come from environment variables, never from code."""
from __future__ import annotations
import os
import pathlib

import os as _os, pathlib as _pl
_envf = _pl.Path(__file__).resolve().parent / ".env"
if _envf.exists():  # simple KEY=value lines; this file is gitignored, never share it
    for _ln in _envf.read_text(encoding="utf-8").splitlines():
        _ln = _ln.strip()
        if _ln and not _ln.startswith("#") and "=" in _ln:
            _k, _v = _ln.split("=", 1)
            if _k.strip() == "ANTHROPIC_API_KEY" and not _v.strip().startswith("sk-ant"):
                continue  # ignore empty/placeholder keys
            _os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))


ROOT = pathlib.Path(__file__).resolve().parent
OUT = ROOT / "output"
ASSETS = ROOT / "assets"
SERIES_FILE = ROOT / "series.json"

BRAND = os.environ.get("VC_BRAND", "MySamriddhi")
CLAUDE_MODEL = os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5")
ELEVEN_MODEL = os.environ.get("ELEVEN_MODEL", "eleven_v3")

# The three reels made every day, in this order.
VIDEO_TYPES = ["teaching", "news", "trending"]
TYPE_LABEL = {"teaching": "TEACHING", "news": "NEWS", "trending": "TRENDING"}

# (spoken in the voice-over, shown on screen) for "comment ___" in the CTA.
CTA_KEYWORDS = {
    "teaching": ("सौ", "100"),
    "news": ("न्यूज़", "NEWS"),
    "trending": ("बेसिक", "BASIC"),
}

DISCLAIMER = "Educational content only. Not investment advice."
DISCLAIMER_HI = "यह शैक्षणिक सामग्री है • केवल सीखने के लिए, निवेश सलाह नहीं"

W, H = 1080, 1920
FPS = 30
END_CARD_SECONDS = 3.5
TARGET_SECONDS = (40, 110)  # warn outside this range
