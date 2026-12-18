#!/usr/bin/env python3
"""Make the 30-day "Zero to 100" teaching videos from the stored lesson plan (series.json).

Order for every day: lesson plan -> Claude writes the script -> ElevenLabs makes the VOICE FIRST ->
the video is built around that audio -> final check.

  python make_series.py --next             the next day not made yet
  python make_series.py --day 2            one specific day
  python make_series.py --days 2-5         a range
  python make_series.py --all              every day not made yet (long!)
  add --stop-after scripts   to write scripts only (no ElevenLabs credits used)
  add --mock                 offline test

Output: output/series/day02/video.mp4 (+ cover images, caption.txt, script.json, report.json)
"""
from __future__ import annotations
import argparse
import datetime as dt
import os
import sys

import config
import series


def parse_days(a) -> list[int]:
    if a.all:
        return series.pending_days()
    if a.next:
        n = series.next_pending()
        return [n["day"]] if n else []
    if a.day:
        return [a.day]
    if a.days:
        lo, hi = a.days.split("-")
        return list(range(int(lo), int(hi) + 1))
    return []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--next", action="store_true")
    ap.add_argument("--day", type=int)
    ap.add_argument("--days", help="range like 2-5")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--stop-after", choices=["scripts", "voice", "video"], default="video")
    ap.add_argument("--mock", action="store_true")
    a = ap.parse_args()
    if a.mock:
        os.environ["VC_MOCK"] = "1"
    days = parse_days(a)
    if not days:
        print("Nothing to do. Use --next, --day N, --days A-B or --all.")
        return 1
    import run_daily
    results = []
    for d in days:
        s = series.get(d)
        if not s:
            print(f"Day {d} is not in series.json")
            continue
        print(f"Day {d}/{s['of']}: {s['topic']}")
        pick = {"type": "teaching", "topic": s["topic"], "angle": s["lesson"].get("goal", ""), "series": s}
        folder = config.OUT / "series" / f"day{d:02d}"
        try:
            r = run_daily.make_one(pick, dt.date.today().isoformat(), folder, a.stop_after, a.mock)
        except Exception as exc:
            r = {"status": f"error: {exc}"}
        results.append((d, s["topic"], r["status"]))
        print(f"  -> {r['status']}")
    print()
    for d, t, st in results:
        print(f"Day {d:>2} {t}: {st}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
