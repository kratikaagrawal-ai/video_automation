"""Make the voice-over in ElevenLabs Producer through the browser, using YOUR logged-in ElevenLabs.

The API voice is not as good as Producer, so this drives Producer with Playwright:
  script -> pasted into Producer with voice/pace/pause directions -> audio generated -> downloaded
  -> saved as <video folder>/my_voice.mp3, which the video builder always uses.

One-time login (a separate Chrome profile is kept in .eleven_profile/, gitignored):
    python voice_producer.py --login
Test on an existing video folder:
    python voice_producer.py output/2026-12-18/news
Needs credits in the ElevenLabs account: if it is out of credits this stops with a clear error and
NEVER pays or upgrades by itself.
"""
from __future__ import annotations
import json
import os
import pathlib
import re
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent
PROFILE = pathlib.Path(os.environ.get("ELEVEN_PROFILE_DIR", ROOT / ".eleven_profile"))
PRODUCER = "https://elevenlabs.io/app/producer"
VOICE_NAME = os.environ.get("PRODUCER_VOICE", "Devi")
MODEL_NAME = os.environ.get("PRODUCER_MODEL", "Eleven v4")
WAIT_SECONDS = int(os.environ.get("PRODUCER_WAIT", "420"))


def producer_text(script: dict) -> str:
    """One continuous flowing speech: scenes are lines of the same story, joined with a single line break (a natural
    breath, not a pause). No pauses are forced between scenes, and long dead-air tags are softened to a short beat."""
    lines = [re.sub(r"\[long pause\]", "[short pause]", sc["narration"].strip(), flags=re.I) for sc in script["scenes"]]
    return "\n".join(lines)


def build_prompt(script: dict) -> str:
    return (
        f"Create a Hindi female voice-over with the voice \"{VOICE_NAME}\" on {MODEL_NAME}. "
        "Read the script below EXACTLY as written, word for word: do not add, remove, translate or reorder anything, "
        "and do not shorten it. The square-bracket tags such as [excited], [calm], [serious], [nervous], [sighs], "
        "[short pause], [long pause] are acting directions: follow them, never read them aloud. "
        "Delivery: natural, warm, human, a little slower than normal speech. Open with energy on the first line (it is the hook), "
        "keep the middle steady and clear, slow down on the key lesson, end friendly and confident. "
        "'...' is a small beat. Make it ONE continuous, flowing narration like a real person telling a story: each line connects to the next with only a natural breath, no long silences, no stop-and-start, no reset in tone between lines; the energy rises and falls smoothly. One single take for the whole script, no background music. "
        "Generate it now without asking questions.\n\nSCRIPT:\n\n" + producer_text(script)
    )


def _ensure_logged_in(page, log) -> None:
    page.goto(PRODUCER, wait_until="domcontentloaded")
    page.wait_for_timeout(4000)
    if "/app/" in page.url and "sign" not in page.url and "login" not in page.url:
        return
    log("  ElevenLabs is not logged in: please log in in the Chrome window that opened (waiting up to 5 minutes)...")
    page.wait_for_url(re.compile(r"elevenlabs\.io/app/"), timeout=300_000)
    page.goto(PRODUCER, wait_until="domcontentloaded")
    page.wait_for_timeout(3000)


def _out_of_credits(page) -> bool:
    try:
        return page.get_by_role("button", name=re.compile(r"Upgrade to ")).first.is_visible(timeout=300) or \
            page.get_by_text(re.compile(r"You'?re (low|out) (on|of) credits", re.I)).first.is_visible(timeout=300) and \
            page.get_by_role("dialog").count() > 0
    except Exception:
        return False


def _duration(path: pathlib.Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
                         capture_output=True, text=True)
    return float(out.stdout.strip() or 0)


def make(script: dict, folder: pathlib.Path, log=print, headless: bool = False) -> pathlib.Path:
    from playwright.sync_api import sync_playwright, TimeoutError as PWTimeout
    folder.mkdir(parents=True, exist_ok=True)
    prompt = build_prompt(script)
    (folder / "producer_prompt.txt").write_text(prompt, encoding="utf-8")
    raw = folder / "_producer_download"
    PROFILE.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        kw = dict(user_data_dir=str(PROFILE), headless=headless, accept_downloads=True, viewport={"width": 1400, "height": 900})
        try:
            ctx = p.chromium.launch_persistent_context(channel="chrome", **kw)
        except Exception:
            ctx = p.chromium.launch_persistent_context(**kw)
        try:
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            _ensure_logged_in(page, log)
            box = page.locator("[role='textbox'], textarea, [contenteditable='true']").first
            box.wait_for(timeout=30_000)
            box.click()
            page.keyboard.insert_text(prompt)
            page.wait_for_timeout(800)
            send = page.get_by_role("button", name="Send", exact=True)
            if send.count() and send.first.is_enabled():
                send.first.click()
            else:
                page.keyboard.press("Enter")
            log("  prompt sent to Producer; waiting for the audio...")
            dl = page.get_by_role("button", name="Download", exact=True)
            end = time.time() + WAIT_SECONDS
            while time.time() < end:
                if _out_of_credits(page):
                    raise RuntimeError("ElevenLabs account is out of credits (Producer needs credits). Not paying/upgrading automatically.")
                if dl.count() and dl.last.is_visible():
                    page.wait_for_timeout(2500)  # let the take finish rendering
                    break
                page.wait_for_timeout(2000)
            else:
                raise RuntimeError("Producer did not give a downloadable audio in time")
            try:
                with page.expect_download(timeout=10_000) as di:
                    dl.last.click()
            except PWTimeout:  # a format menu opened instead of a direct download
                with page.expect_download(timeout=20_000) as di:
                    page.get_by_role("menuitem", name=re.compile("mp3", re.I)).first.click()
            di.value.save_as(str(raw))
        finally:
            ctx.close()
    out = folder / "my_voice.mp3"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-vn", "-c:a", "libmp3lame", "-b:a", "192k", str(out)], check=True)
    raw.unlink(missing_ok=True)
    d = _duration(out)
    if d < 10:
        out.unlink(missing_ok=True)
        raise RuntimeError(f"downloaded audio is too short ({d:.1f}s)")
    (folder / "word_timings.json").unlink(missing_ok=True)  # timings of an older API voice would not match this audio
    (folder / "producer_voice.json").write_text(json.dumps({"voice": VOICE_NAME, "model": MODEL_NAME, "seconds": round(d, 1)}), encoding="utf-8")
    log(f"  Producer voice saved: {out.name} ({d:.0f}s)")
    return out


def login_only() -> None:
    from playwright.sync_api import sync_playwright
    PROFILE.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        try:
            ctx = p.chromium.launch_persistent_context(str(PROFILE), channel="chrome", headless=False)
        except Exception:
            ctx = p.chromium.launch_persistent_context(str(PROFILE), headless=False)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        _ensure_logged_in(page, print)
        print("Logged in. This window can be closed; the login is saved for the next runs.")
        input("Press Enter here to close the browser... ")
        ctx.close()


if __name__ == "__main__":
    if "--login" in sys.argv:
        login_only()
    elif len(sys.argv) > 1:
        fol = pathlib.Path(sys.argv[1])
        make(json.loads((fol / "script.json").read_text(encoding="utf-8")), fol)
    else:
        print(__doc__)
