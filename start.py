#!/usr/bin/env python3
"""python start.py  ->  asks which video to make, then makes it completely:

  1  Zero to 100 (teaching, asks which day)      } three components, each does
  2  News        (today's most exciting news)    } research -> script -> voice FIRST -> video -> strict QA
  3  Trending    (what is trending today)        }
  4  All         runs components 1, 2 and 3 one after another

Every component goes through the same shared pipeline. You only choose the video (and the day); everything else is
automatic: problems in the script or the video are found and fixed by the pipeline itself, and a finished video is
always delivered, with notes about anything it fixed.
python start.py --mock   offline test, no keys needed.
"""
from __future__ import annotations
import argparse
import datetime as dt
import json
import os
import traceback
import urllib.parse

import config
import series


def web_refs(topic: str, mock: bool) -> list[str]:
    """Titles of trending YouTube videos for the topic. Used only as ideas, never copied."""
    if mock:
        return [f"{topic} explained in 60 seconds", f"{topic} mistakes beginners make"]
    refs: list[str] = []
    try:
        from playwright.sync_api import sync_playwright
        q = urllib.parse.quote(f"{topic} share market hindi")
        with sync_playwright() as p:
            try:
                b = p.chromium.launch(channel="chrome", headless=True)
            except Exception:
                b = p.chromium.launch(headless=True)
            pg = b.new_page()
            pg.goto(f"https://www.youtube.com/results?search_query={q}&sp=CAMSAhAB", timeout=30000)
            pg.wait_for_timeout(2500)
            refs += [t.strip() for t in pg.eval_on_selector_all("a#video-title", "els=>els.map(e=>e.textContent)")][:8]
            b.close()
    except Exception as e:
        print(f"  (YouTube search skipped: {e})")
    return [r for r in dict.fromkeys(refs) if r][:12]


def earlier_hooks(day: int) -> list[str]:
    out = []
    for d in range(1, day):
        f = config.OUT / "series" / f"day{d:02d}" / "script.json"
        if f.exists():
            try:
                sc = json.loads(f.read_text(encoding="utf-8"))["scenes"]
                out.append(f"Day {d} hook: {sc[0].get('title','')} | {sc[0].get('narration','')[:120]}")
            except Exception:
                pass
    return out


MADE = config.OUT / "made.json"
_SESSION_CANDS: list | None = None


def made_titles() -> set[str]:
    try:
        return {m.get("source_title") for m in json.loads(MADE.read_text(encoding="utf-8")) if m.get("source_title")}
    except Exception:
        return set()


def record_made(pick: dict, folder: str) -> None:
    try:
        log = json.loads(MADE.read_text(encoding="utf-8")) if MADE.exists() else []
    except Exception:
        log = []
    log.append({"when": dt.datetime.now().isoformat(timespec="seconds"), "type": pick["type"], "topic": pick["topic"],
                "source_title": (pick.get("source") or {}).get("title"), "folder": folder})
    MADE.parent.mkdir(parents=True, exist_ok=True)
    MADE.write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")


def archive(folder) -> None:
    """A new video never reuses or overwrites an old one: the old folder is kept under a time-stamped name."""
    if folder.exists() and any(folder.iterdir()):
        stamp = dt.datetime.fromtimestamp(folder.stat().st_mtime).strftime("%H%M%S")
        dest = folder.with_name(f"{folder.name}_{stamp}")
        n = 1
        while dest.exists():
            n += 1
            dest = folder.with_name(f"{folder.name}_{stamp}_{n}")
        folder.rename(dest)


class State:
    """What one request shares: today's date, the chosen day, and (lazily) the topics picked for it."""
    def __init__(self, mock: bool, day: int | None):
        self.mock, self.day, self.date = mock, day, dt.date.today().isoformat()
        self._picks: dict | None = None
        self.made: list[tuple[dict, str]] = []

    def picks(self) -> dict:
        global _SESSION_CANDS
        if self._picks is None:
            import research
            import topics
            if _SESSION_CANDS is None:
                print("\nResearching today's finance news and trends...")
                _SESSION_CANDS = research.collect()
            done = made_titles()
            cands = [c for c in _SESSION_CANDS if c["title"] not in done] or _SESSION_CANDS
            print(f"  {len(cands)} fresh items found; Claude is choosing the topics...")
            nxt = series.next_pending()
            self._picks = {p["type"]: p for p in topics.select(cands, self.date, self.day or (nxt["day"] if nxt else 1))}
        return self._picks


def prep_teaching(st: State):
    s = series.get(st.day)
    print(f"\nDay {st.day}/{s['of']}: {s['topic']} - searching YouTube for what is trending on it...")
    refs = web_refs(s["topic"], st.mock)
    for r in refs:
        print("  -", r)
    pick = {"type": "teaching", "topic": s["topic"], "angle": s["lesson"].get("goal", ""),
            "series": s, "refs": refs, "avoid": earlier_hooks(st.day)}
    return pick, config.OUT / "series" / f"day{st.day:02d}"


def prep_from_research(kind: str):
    def prep(st: State):
        return st.picks()[kind], config.OUT / st.date / kind
    return prep


# One entry per video type. Adding a 4th type = one more line here; the pipeline and the QA are shared.
COMPONENTS = {
    "1": ("Zero to 100 (teaching)", prep_teaching),
    "2": ("News", prep_from_research("news")),
    "3": ("Trending", prep_from_research("trending")),
}


def ask_menu() -> list[str]:
    print("\nWhich video do you want to make?")
    for k, (name, _) in COMPONENTS.items():
        print(f"  {k}. {name}")
    print("  4. All three\n")
    while True:
        c = input("Type 1, 2, 3 or 4: ").strip()
        if c in COMPONENTS:
            return [c]
        if c == "4":
            return list(COMPONENTS)
        print("Please type 1, 2, 3 or 4.")


def ask_day() -> int:
    nxt = series.next_pending()
    default = nxt["day"] if nxt else 1
    while True:
        raw = input(f"Which day of Zero to 100 is today? (1-30) [{default}]: ").strip()
        day = int(raw) if raw.isdigit() else (default if not raw else 0)
        if series.get(day):
            return day
        print("Please type a day from 1 to 30.")


def folder_for(key: str, st: State):
    return (config.OUT / "series" / f"day{st.day:02d}") if key == "1" else config.OUT / st.date / ("news" if key == "2" else "trending")


def existing_output(folder) -> dict | None:
    """The script of an earlier video made in this folder, if there is one."""
    try:
        if (folder / "video.mp4").exists():
            return json.loads((folder / "script.json").read_text(encoding="utf-8"))
    except Exception:
        pass
    return None


def ask_redo(topic: str) -> str:
    print(f"\nA video for this choice already exists:  {topic}")
    print("  1. Regenerate the SCRIPT   (new script, then new voice and new video)")
    print("  2. Regenerate the VOICE    (same script, new voice, new video)")
    print("  3. Regenerate the VIDEO    (same script and same voice, only the video is rebuilt)")
    print("  4. Make a NEW video on a new topic")
    while True:
        c = input("Type 1, 2, 3 or 4: ").strip()
        if c in ("1", "2", "3", "4"):
            return {"1": "script", "2": "voice", "3": "video", "4": "new"}[c]
        print("Please type 1, 2, 3 or 4.")


def prepare_redo(folder, mode: str) -> None:
    """Keep a copy of the old video, then remove only what is going to be remade (everything before it is reused)."""
    import shutil
    stamp = dt.datetime.now().strftime("%H%M%S")
    shutil.copytree(folder, folder.with_name(f"{folder.name}_{stamp}"), ignore=shutil.ignore_patterns("frames"))
    voice_files = ["voice.mp3", "voice.wav", "voice.m4a", "voice.json", "word_timings.json"]
    gone = {"script": ["script.json"] + voice_files, "voice": voice_files, "video": []}[mode] + ["video.mp4"]
    if mode in ("script", "voice") and (folder / "producer_voice.json").exists():  # Producer-made voice: a redo makes a new one
        gone += [f"my_voice.{e}" for e in ("mp3", "wav", "m4a")] + ["producer_voice.json"]
    for name in gone:
        (folder / name).unlink(missing_ok=True)


def pick_from_old(key: str, old: dict, st: State, mode: str) -> dict:
    """Rebuild the brief from the saved script so a redo works on the SAME topic (no new research, no new topic)."""
    pick = {"type": old["type"], "topic": old["topic"], "angle": old.get("angle", ""), "source": old.get("source")}
    if key == "1":
        s = series.get(st.day)
        pick.update(series=s, avoid=earlier_hooks(st.day), angle=s["lesson"].get("goal", ""))
        pick["refs"] = web_refs(s["topic"], st.mock) if mode == "script" else []
    return pick


def run_request(chosen: list[str], mock: bool, stop_after: str) -> list[dict]:
    import run_daily
    st = State(mock, ask_day() if "1" in chosen else None)
    results = []
    for key in chosen:
        name, prep = COMPONENTS[key]
        fresh = True
        try:
            folder = folder_for(key, st)
            old = existing_output(folder)
            mode = ask_redo(old["topic"]) if old else "new"
            if mode in ("script", "voice", "video"):
                pick = pick_from_old(key, old, st, mode)
                prepare_redo(folder, mode)
                fresh = False
            else:
                pick, folder = prep(st)
                archive(folder)  # a new video never overwrites an old one
            print(f"\n=== {name.upper()}: {pick['topic']}  ({'new video' if fresh else 'redo: ' + mode}) ===")
            r = run_daily.make_one(pick, st.date, folder, stop_after, mock, reuse=(mode == "video" or mode == "voice"))
            r["folder"] = str(folder)
            if fresh and str(r["status"]).startswith("PASS") and not mock:
                record_made(pick, str(folder))
        except Exception as exc:
            traceback.print_exc()
            r = {"type": name, "topic": "?", "status": f"error: {exc}", "folder": ""}
        results.append(r)
        print(f"  -> {r['status']}")
    print("\n===== SUMMARY =====")
    for r in results:
        print(f"{r['type']:9} {r['status']:14} {r['topic']}")
        if str(r["status"]).startswith("PASS"):
            print(f"          video: {r['folder']}/video.mp4")
        for k in ("detail", "problems"):
            for line in (r.get(k) or []) if isinstance(r.get(k), list) else ([r[k]] if r.get(k) else []):
                print(f"          note: {line}")
    return results


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock", action="store_true")
    ap.add_argument("--stop-after", choices=["scripts", "voice", "video"], default="video")
    a = ap.parse_args()
    if a.mock:
        os.environ["VC_MOCK"] = "1"
    ok = True
    while True:
        results = run_request(ask_menu(), a.mock, a.stop_after)
        ok = ok and all(str(r["status"]).startswith("PASS") for r in results)
        again = input("\nPress Enter to make another video, or type q to quit: ").strip().lower()
        if again.startswith("q"):
            return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
