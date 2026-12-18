"""Step 5: when does each scene start and end in the voice-over?

Narration is written one paragraph per scene, so the pauses between scenes are real silences
in the audio. We find the silences with ffmpeg, then snap each expected scene boundary to the
nearest silence. If none is close, we fall back to splitting by text length.
"""
from __future__ import annotations
import re
import subprocess

from voice import strip_tags


def duration(path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


def silences(path, noise: str = "-32dB", min_len: float = 0.18) -> list[tuple[float, float]]:
    res = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af",
                          f"silencedetect=noise={noise}:d={min_len}", "-f", "null", "-"],
                         capture_output=True, text=True)
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", res.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", res.stderr)]
    return list(zip(starts, ends))


def bounds_from_words(audio, word_times: dict, n: int) -> list[tuple[float, float]] | None:
    """Exact scene changes from the voice's own word timings: each cut sits in the pause between two scenes."""
    d = duration(audio)
    first, last = [], []
    for i in range(n):
        w = word_times.get(str(i)) or []
        if not w:
            return None
        first.append(w[0][0])
        last.append(w[-1][1])
    cuts = [(last[i] + first[i + 1]) / 2 for i in range(n - 1)]
    edges = [0.0] + cuts + [d]
    if any(edges[i + 1] - edges[i] < 1.0 for i in range(n)) or any(b < a for a, b in zip(edges, edges[1:])):
        return None
    return [(edges[i], edges[i + 1]) for i in range(n)]


def _scene_bounds_raw(audio, narrations: list[str], word_times: dict | None = None) -> list[tuple[float, float]]:
    if word_times:
        exact = bounds_from_words(audio, word_times, len(narrations))
        if exact:
            return exact
    d = duration(audio)
    n = len(narrations)
    lens = [max(1, len(strip_tags(t).strip())) for t in narrations]
    total = sum(lens)
    expected, acc = [], 0
    for L in lens[:-1]:
        acc += L
        expected.append(d * acc / total)
    mids = [(s + e) / 2 for s, e in silences(audio) if s > 0.5 and e < d - 0.3]
    window = max(1.5, 0.35 * d / n)
    cuts, last = [], 0.0
    for e in expected:
        cands = [m for m in mids if m > last + 1.0 and abs(m - e) <= window]
        cut = min(cands, key=lambda m: abs(m - e)) if cands else max(e, last + 1.0)
        cuts.append(cut)
        last = cut
    edges = [0.0] + cuts + [d]
    return [(edges[i], edges[i + 1]) for i in range(n)]


LEAD = 0.18  # the next picture appears just before its first word, the way a human editor cuts: flows, no late/abrupt change


def scene_bounds(audio, narrations: list[str], word_times: dict | None = None) -> list[tuple[float, float]]:
    b = _scene_bounds_raw(audio, narrations, word_times)
    if len(b) < 2:
        return b
    edges = [b[0][0]] + [e[0] - LEAD for e in b[1:]] + [b[-1][1]]
    if any(edges[i + 1] - edges[i] < 1.0 for i in range(len(b))):
        return b
    return [(edges[i], edges[i + 1]) for i in range(len(b))]
