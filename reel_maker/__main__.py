"""python -m reel_maker make --topic "Bank locker rules" [--format hidden_rule] [--source file.txt] [--proof-image shot.png]
   python -m reel_maker make --script my_script.json
   python -m reel_maker daily --auto            (research today's news, make 3 reels)
   python -m reel_maker daily --file items.json (list of {"topic":..} / {"script":..})
   python -m reel_maker test                    (compliance exam: 15 bad must block, 9 of 10 good must pass)
Add --mock for an offline test with fake data and beep audio."""
from __future__ import annotations
import argparse
import json
import os
import pathlib
import sys
import unittest

from .pipeline import auto_items, make_reel, run_daily
from .templates import TEMPLATES


def main() -> int:
    ap = argparse.ArgumentParser(prog="reel_maker")
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("--topic")
    m.add_argument("--script", help="JSON file, plain-text file, or the script text itself")
    m.add_argument("--source", help="text, or a path to a text file with the source article/rule")
    m.add_argument("--source-name")
    m.add_argument("--format", choices=sorted(TEMPLATES))
    m.add_argument("--proof-image")
    m.add_argument("--gated", action="store_true")
    m.add_argument("--mock", action="store_true")
    d = sub.add_parser("daily")
    d.add_argument("--auto", action="store_true")
    d.add_argument("--file")
    d.add_argument("--mock", action="store_true")
    sub.add_parser("test")
    a = ap.parse_args()

    if a.cmd == "test":
        suite = unittest.defaultTestLoader.discover(str(pathlib.Path(__file__).parent / "tests"), top_level_dir=str(pathlib.Path(__file__).parent.parent))
        return 0 if unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful() else 1
    if a.cmd == "make":
        src = a.source
        if src and pathlib.Path(src).exists():
            src = pathlib.Path(src).read_text(encoding="utf-8")
        r = make_reel(topic=a.topic, script=a.script, source=src, source_name=a.source_name, fmt=a.format,
                      proof_image=a.proof_image, gated=a.gated, mock=a.mock)
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0 if r["status"] == "PASS" else 1
    if a.mock:
        os.environ["VC_MOCK"] = "1"
    items = auto_items() if a.auto else json.loads(pathlib.Path(a.file).read_text(encoding="utf-8"))
    out = run_daily(items, mock=a.mock)
    return 0 if all(r["status"] == "PASS" for r in out["results"]) else 1


if __name__ == "__main__":
    sys.exit(main())
