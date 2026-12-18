"""The 'Zero to 100' 30-day list: which day is next, and mark days as made."""
from __future__ import annotations
import json

import config


def load() -> dict:
    return json.loads(config.SERIES_FILE.read_text(encoding="utf-8"))


def get(day: int) -> dict | None:
    data = load()
    days = data["days"]
    for i, d in enumerate(days):
        if d["day"] == day:
            tomorrow = days[i + 1]["topic"] if i + 1 < len(days) else None
            return {"day": d["day"], "of": len(days), "topic": d["topic"], "status": d["status"],
                    "tomorrow": tomorrow, "series": data.get("name", ""), "lesson": d.get("lesson", {})}
    return None


def next_pending() -> dict | None:
    for d in load()["days"]:
        if d["status"] != "made":
            return get(d["day"])
    return None


def pending_days() -> list[int]:
    return [d["day"] for d in load()["days"] if d["status"] != "made"]


def mark_made(day: int) -> None:
    data = load()
    for d in data["days"]:
        if d["day"] == day:
            d["status"] = "made"
    config.SERIES_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
