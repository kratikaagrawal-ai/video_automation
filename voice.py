"""Step 4: the voice-over, made BEFORE any video.

ElevenLabs (Eleven v3) is asked for the audio WITH word-level timestamps, so every caption word and every scene
change in the video is timed to the real voice. Nothing here needs a human:

  * temporary ElevenLabs trouble (429 / 5xx / network)  -> retried with a pause
  * ElevenLabs still refuses (key, credits)             -> the free Hindi voice is used, loudly announced
  * a leftover voice.mp3 from a test run or from an older script is never reused (see voice.json)
  * audio you made yourself is used if you save it as my_voice.mp3 in the video's folder
"""
from __future__ import annotations
import base64
import hashlib
import json
import os
import pathlib
import re
import subprocess
import time

import requests

import config


def voice_settings() -> dict:
    """Human-sounding defaults: a little slower and more expressive. Tune in .env: ELEVEN_SPEED (0.7-1.2), ELEVEN_STABILITY
    (v3 takes 0.0 Creative / 0.5 Natural / 1.0 Robust), ELEVEN_STYLE (0-1)."""
    s = {"stability": float(os.environ.get("ELEVEN_STABILITY", "0.5")), "similarity_boost": 0.8,
         "style": float(os.environ.get("ELEVEN_STYLE", "0.45")), "use_speaker_boost": True}
    sp = os.environ.get("ELEVEN_SPEED", "0.85").strip()
    if sp:
        s["speed"] = float(sp)
    return s


class VoiceSkipped(RuntimeError):
    pass


TAG = re.compile(r"\[[^\]]*\]")


def strip_tags(text: str) -> str:
    return TAG.sub("", text or "")


def _sep(script: dict, i: int) -> str:
    """What is spoken between scene i and scene i+1 in ONE take. The script's pause_after becomes a real breath the voice
    performs (a voice effect tag), so a single flowing take still has its pauses and no scene sounds stitched on."""
    sc, n = script["scenes"][i], len(script["scenes"])
    if i >= n - 1:
        return ""
    p = scene_pause(sc, i, n)
    if p >= 0.7:
        return " [long pause] "
    if p >= 0.45:
        return " [pause] "
    if p >= 0.28:
        return " [short pause] "
    return " "


def narration(script: dict) -> str:
    sc = script["scenes"]
    return "".join(s["narration"].strip() + _sep(script, i) for i, s in enumerate(sc))


def narration_hash(script: dict) -> str:
    return hashlib.sha256(narration(script).encode("utf-8")).hexdigest()[:16]


def find_audio(folder: pathlib.Path) -> pathlib.Path | None:
    for ext in ("mp3", "wav", "m4a"):
        p = folder / f"voice.{ext}"
        if p.exists():
            return p
    return None


def _meta_path(folder: pathlib.Path) -> pathlib.Path:
    return folder / "voice.json"


def _reusable(script: dict, folder: pathlib.Path) -> pathlib.Path | None:
    """An existing voice file is reused only if it is the real voice for THIS narration."""
    for ext in ("mp3", "wav", "m4a"):  # audio you made yourself: name it my_voice.mp3 and it is always used
        mine = folder / f"my_voice.{ext}"
        if mine.exists():
            return mine
    audio = find_audio(folder)
    mp = _meta_path(folder)
    if not audio or not mp.exists():  # a voice file with no record of how it was made is never trusted
        return None
    try:
        meta = json.loads(mp.read_text(encoding="utf-8"))
    except Exception:
        return None
    if meta.get("narration") != narration_hash(script):
        return None
    if meta.get("source") == "mock" and not os.environ.get("VC_MOCK"):
        return None
    if bool(os.environ.get("VC_MOCK")) != (meta.get("source") == "mock"):
        return None
    return audio


def _save_meta(folder: pathlib.Path, script: dict, source: str, words: dict | None) -> None:
    _meta_path(folder).write_text(json.dumps({"source": source, "narration": narration_hash(script)}), encoding="utf-8")
    wp = folder / "word_timings.json"
    if words:
        wp.write_text(json.dumps(words), encoding="utf-8")
    elif wp.exists():
        wp.unlink()


def load_word_times(folder: pathlib.Path, script: dict) -> dict | None:
    wp = folder / "word_timings.json"
    if not wp.exists():
        return None
    try:
        data = json.loads(wp.read_text(encoding="utf-8"))
    except Exception:
        return None
    for i, sc in enumerate(script["scenes"]):
        words = strip_tags(sc["narration"]).split()
        if len(data.get(str(i), [])) != len(words):
            return None
    return data


def synthesize(script: dict, folder: pathlib.Path, keep: bool = False) -> pathlib.Path:
    """keep=True (redo of the video only): the saved voice is used as it is, whatever made it."""
    if keep and find_audio(folder):
        return find_audio(folder)
    existing = _reusable(script, folder)
    if existing:
        return existing
    for old in ("voice.mp3", "voice.wav", "voice.m4a", "word_timings.json"):
        (folder / old).unlink(missing_ok=True)
    out = folder / "voice.mp3"
    if os.environ.get("VC_MOCK"):
        _mock_audio(script, out)
        _save_meta(folder, script, "mock", None)
        return out
    if os.environ.get("VC_VOICE", "").lower() == "edge":
        _edge_audio(script, out)
        _save_meta(folder, script, "edge", None)
        return out
    key, voice = os.environ.get("ELEVENLABS_API_KEY"), os.environ.get("ELEVENLABS_VOICE_ID")
    if key and voice:
        try:
            if os.environ.get("VC_VOICE_MODE", "single") == "scene":
                try:
                    words = _eleven_scenes(script, out, key, voice)
                except Exception as exc:
                    print(f"  (scene-by-scene voice failed: {exc}; trying one single take)")
                    words = _eleven_audio(script, out, key, voice)
            else:
                words = _eleven_audio(script, out, key, voice)
            _save_meta(folder, script, "elevenlabs", words)
            return out
        except Exception as exc:  # never stop the video for a voice problem
            print(f"\n  !! ElevenLabs could not make the voice ({exc}).\n"
                  f"  !! Using the free Hindi voice for THIS video so it still gets made.\n")
    else:
        print("\n  !! ELEVENLABS_API_KEY / ELEVENLABS_VOICE_ID missing in .env: using the free Hindi voice.\n")
    _edge_audio(script, out)
    _save_meta(folder, script, "edge", None)
    return out


# ------------------------------------------------------------------ ElevenLabs with timestamps
def _eleven_audio(script: dict, out: pathlib.Path, key: str, voice: str) -> dict | None:
    text = narration(script)
    body = {"text": text, "model_id": config.ELEVEN_MODEL,
            "voice_settings": voice_settings(),
            "apply_text_normalization": "auto"}
    if os.environ.get("ELEVEN_SEED", "").strip():
        body["seed"] = int(os.environ["ELEVEN_SEED"])  # same seed = a more repeatable voice between takes
    headers = {"xi-api-key": key, "Content-Type": "application/json"}
    last = ""
    for attempt in range(4):
        try:
            r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps"
                              f"?output_format=mp3_44100_128", headers=headers, json=body, timeout=300)
        except requests.RequestException as exc:
            last = f"network: {exc}"
            time.sleep(4 * (attempt + 1))
            continue
        if r.status_code == 200:
            data = r.json()
            out.write_bytes(base64.b64decode(data["audio_base64"]))
            return _word_times(script, data.get("alignment") or data.get("normalized_alignment"))
        last = f"{r.status_code}: {r.text[:200]}"
        if r.status_code in (400, 422) and "speed" in body["voice_settings"] and "speed" in r.text.lower():
            body["voice_settings"].pop("speed")  # this model does not take speed: carry on without it
            continue
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(5 * (attempt + 1))
            continue
        break
    # the timestamps route failed: try the plain route once (no word timings, silence-based timing is used)
    try:
        r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}?output_format=mp3_44100_128",
                          headers=headers, json=body, timeout=300)
        if r.status_code == 200:
            out.write_bytes(r.content)
            return None
        last = f"{r.status_code}: {r.text[:200]}"
    except requests.RequestException as exc:
        last = f"network: {exc}"
    raise RuntimeError(last)


PAUSE = {"hook": 0.45, "cta": 0.0}


def scene_pause(sc: dict, i: int, n: int) -> float:
    """Seconds of silence after a scene. The script sets it (a long beat before a reveal, a short one inside a thought)."""
    if i == n - 1:
        return 0.0
    try:
        p = float(sc.get("pause_after"))
    except (TypeError, ValueError):
        p = PAUSE.get(sc.get("kind"), 0.32)
    return min(1.0, max(0.08, p))


def _tts_one(text: str, key: str, voice: str) -> tuple[bytes, dict | None]:
    body = {"text": text, "model_id": config.ELEVEN_MODEL,
            "voice_settings": voice_settings(),
            "apply_text_normalization": "auto"}
    headers = {"xi-api-key": key, "Content-Type": "application/json"}
    last = ""
    for attempt in range(4):
        try:
            r = requests.post(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps?output_format=mp3_44100_128",
                              headers=headers, json=body, timeout=300)
        except requests.RequestException as exc:
            last = f"network: {exc}"
            time.sleep(4 * (attempt + 1))
            continue
        if r.status_code == 200:
            data = r.json()
            return base64.b64decode(data["audio_base64"]), (data.get("alignment") or data.get("normalized_alignment"))
        last = f"{r.status_code}: {r.text[:200]}"
        if r.status_code in (400, 422) and "speed" in body["voice_settings"] and "speed" in r.text.lower():
            body["voice_settings"].pop("speed")  # this model does not take speed: carry on without it
            continue
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(5 * (attempt + 1))
            continue
        break
    raise RuntimeError(last)


def _dur(path: pathlib.Path) -> float:
    res = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
                         capture_output=True, text=True, check=True)
    return float(res.stdout.strip())


def _eleven_scenes(script: dict, out: pathlib.Path, key: str, voice: str) -> dict | None:
    """One ElevenLabs take per scene, joined with a chosen pause after each scene. Every scene starts exactly where its
    picture starts, and the pauses (a held breath before a reveal) are decided by the script, not left to chance."""
    folder = out.parent
    scenes = script["scenes"]
    parts, words, t, ok = [], {}, 0.0, True
    for i, sc in enumerate(scenes):
        text = sc["narration"].strip()
        mp3, al = _tts_one(text, key, voice)
        p = folder / f"_scene_{i}.mp3"
        p.write_bytes(mp3)
        d = _dur(p)
        wt = _scene_word_times(text, al)
        if wt is None:
            ok = False
        else:
            words[str(i)] = [[round(t + a, 3), round(t + b, 3)] for a, b in wt]
        pause = scene_pause(sc, i, len(scenes))
        parts.append((p, pause))
        t += d + pause
    args, chain, k = ["ffmpeg", "-y", "-loglevel", "error"], [], 0
    for p, pause in parts:
        args += ["-i", str(p)]
        chain.append(f"[{k}:a]aresample=44100,aformat=channel_layouts=mono[s{k}]")
        k += 1
        if pause > 0:
            args += ["-f", "lavfi", "-t", f"{pause:.3f}", "-i", "anullsrc=r=44100:cl=mono"]
            chain.append(f"[{k}:a]anull[s{k}]")
            k += 1
    concat = "".join(f"[s{j}]" for j in range(k)) + f"concat=n={k}:v=0:a=1[a]"
    subprocess.run([*args, "-filter_complex", ";".join(chain) + ";" + concat, "-map", "[a]", "-c:a", "libmp3lame", "-b:a", "128k", str(out)], check=True)
    for p, _ in parts:
        p.unlink(missing_ok=True)
    return words if ok else None


def _scene_word_times(text: str, al: dict | None) -> list | None:
    if not al:
        return None
    chars = al.get("characters") or []
    t0 = al.get("character_start_times_seconds") or []
    t1 = al.get("character_end_times_seconds") or []
    if not (len(chars) == len(t0) == len(t1) and "".join(chars) == text):
        return None
    masked = TAG.sub(lambda m: " " * len(m.group(0)), text)
    return [[t0[m.start()], max(t1[m.end() - 1], t0[m.start()] + 0.05)] for m in re.finditer(r"\S+", masked)]


def _word_times(script: dict, al: dict | None) -> dict | None:
    """Per scene, the (start, end) second of every spoken word, read from ElevenLabs' character timings."""
    if not al:
        return None
    chars = al.get("characters") or []
    t0 = al.get("character_start_times_seconds") or []
    t1 = al.get("character_end_times_seconds") or []
    text = narration(script)
    if not (len(chars) == len(t0) == len(t1) and "".join(chars) == text):
        return None  # the alignment does not line up with the text we sent: fall back to silence timing
    result, base = {}, 0
    for i, sc in enumerate(script["scenes"]):
        raw = sc["narration"].strip()
        masked = TAG.sub(lambda m: " " * len(m.group(0)), raw)
        words = []
        for m in re.finditer(r"\S+", masked):
            a, b = base + m.start(), base + m.end() - 1
            words.append([round(t0[a], 3), round(max(t1[b], t0[a] + 0.05), 3)])
        result[str(i)] = words
        base += len(raw) + len(_sep(script, i))  # whatever is spoken between scenes (a space or a pause tag)
    return result


# ------------------------------------------------------------------ free fallback and mock
def _edge_audio(script: dict, out: pathlib.Path) -> pathlib.Path:
    """FREE Hindi voice (Microsoft Edge neural voices, no key). Each scene is spoken separately and joined with
    short pauses, so scene timing stays exact. Emotion tags like [excited] are removed (only ElevenLabs v3 uses them)."""
    import asyncio
    import edge_tts
    voice = os.environ.get("EDGE_VOICE", "hi-IN-SwaraNeural")  # female; male: hi-IN-MadhurNeural
    rate = os.environ.get("EDGE_RATE", "-10%")
    folder = out.parent
    parts = []

    async def one(text: str, path: pathlib.Path):
        await edge_tts.Communicate(text, voice, rate=rate).save(str(path))

    async def all_():
        for i, sc in enumerate(script["scenes"]):
            pth = folder / f"_edge_{i}.mp3"
            await one(strip_tags(sc["narration"]).strip(), pth)
            parts.append(pth)
    asyncio.run(all_())
    args = ["ffmpeg", "-y", "-loglevel", "error"]
    chain = []
    k = 0
    for pth in parts:
        args += ["-i", str(pth)]
        chain.append(f"[{k}:a]aresample=44100,aformat=channel_layouts=mono[s{k}]")
        k += 1
        args += ["-f", "lavfi", "-t", f"{max(0.2, scene_pause(script['scenes'][k // 2], k // 2, len(script['scenes']))):.2f}", "-i", "anullsrc=r=44100:cl=mono"]
        chain.append(f"[{k}:a]anull[s{k}]")
        k += 1
    concat = "".join(f"[s{j}]" for j in range(k)) + f"concat=n={k}:v=0:a=1[a]"
    subprocess.run([*args, "-filter_complex", ";".join(chain) + ";" + concat, "-map", "[a]", str(out)], check=True)
    for pth in parts:
        pth.unlink(missing_ok=True)
    return out


def _mock_audio(script: dict, out: pathlib.Path) -> pathlib.Path:
    """Beeps with pauses, shaped like real narration, so timing and rendering can be tested."""
    args = ["ffmpeg", "-y", "-loglevel", "error"]
    chain, k = [], 0
    for i, sc in enumerate(script["scenes"]):
        dur = max(2.0, len(strip_tags(sc["narration"])) * 0.07)
        args += ["-f", "lavfi", "-t", f"{dur:.2f}", "-i", f"sine=frequency={200 + 25 * i}:sample_rate=44100"]
        chain.append(f"[{k}:a]volume=0.5[s{k}]")
        k += 1
        args += ["-f", "lavfi", "-t", "0.5", "-i", "anullsrc=r=44100:cl=mono"]
        chain.append(f"[{k}:a]anull[s{k}]")
        k += 1
    concat = "".join(f"[s{j}]" for j in range(k)) + f"concat=n={k}:v=0:a=1[a]"
    subprocess.run([*args, "-filter_complex", ";".join(chain) + ";" + concat,
                    "-map", "[a]", str(out)], check=True)
    return out
