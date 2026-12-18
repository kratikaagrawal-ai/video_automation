"""The orchestrator: runs the seven agents in order, retries a failed step once, stops with the reason.

    from reel_maker import make_reel, run_daily
    make_reel(topic="Bank locker rules", fmt="hidden_rule")
    make_reel(script="my_script.json")
    run_daily([{"topic": "..."}, {"script": "..."}, {"topic": "...", "source": "..."}])
"""
from __future__ import annotations
import datetime as dt
import json
import os
import pathlib
import traceback

import config

from . import agents
from .templates import REQUIRED_DISCLAIMER, TEMPLATES, pick_format

OUT = config.OUT / "reels"


class StepFailed(RuntimeError):
    def __init__(self, step: str, reason: str):
        super().__init__(f"{step}: {reason}")
        self.step, self.reason = step, reason


def _step(name: str, fn, log):
    """Run once; on an ordinary error run once more; then stop with the reason. Blocks are never retried."""
    for attempt in (1, 2):
        try:
            log(f"  [{name}] {'retrying' if attempt == 2 else 'running'}")
            return fn()
        except agents.Blocked:
            raise
        except Exception as exc:
            if attempt == 2:
                raise StepFailed(name, f"{exc}") from exc
            log(f"  [{name}] failed once: {exc}")


def _slug(s: str) -> str:
    import re
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()[:40] or "reel"


def make_reel(topic: str | None = None, script: dict | str | None = None, source: str | None = None,
              fmt: str | None = None, source_name: str | None = None, proof_image: str | None = None,
              gated: bool = False, out_root: str | pathlib.Path | None = None, mock: bool = False,
              date: str | None = None, name: str | None = None, log=print) -> dict:
    """Topic or script in, finished reel folder out. Returns {"status": "PASS"|"FAIL", "reason", "folder"}."""
    if mock:
        os.environ["VC_MOCK"] = "1"
    date = date or dt.date.today().isoformat()
    text_script, script_dict = None, None
    if isinstance(script, dict):
        script_dict = script
    elif isinstance(script, str):
        p = pathlib.Path(script)
        raw = p.read_text(encoding="utf-8") if p.exists() else script
        try:
            script_dict = json.loads(raw)
        except json.JSONDecodeError:
            text_script = raw
    if not (topic or script_dict or text_script):
        raise ValueError("give a topic or a script")
    fmt = fmt or (script_dict or {}).get("format") or pick_format(dt.date.fromisoformat(date), bool(source))
    if fmt not in TEMPLATES:
        raise ValueError(f"unknown format {fmt!r}; choose from {sorted(TEMPLATES)}")
    label = name or _slug(topic or (script_dict or {}).get("title") or "script")
    folder = pathlib.Path(out_root or OUT) / date / f"{fmt}-{label}"
    folder.mkdir(parents=True, exist_ok=True)
    log(f"Reel: {fmt} / {label}")

    sc: dict = script_dict or {}
    voice_res = caption = comp = quality = None
    try:
        # 1 Script agent (skipped when a ready script is given; plain text only gets structured, never rewritten)
        if not script_dict:
            sc = _step("script", lambda: agents.script_agent(
                topic or "", fmt, source, gated, bool(proof_image), date, text_script), log)
        sc["format"] = fmt
        if script_dict is None:
            sc["disclaimer"] = REQUIRED_DISCLAIMER  # set by code for generated scripts
        if TEMPLATES[fmt]["research"] or sc.get("ra_line"):
            sc["ra_line"] = agents.compliance_rules.ra_line()
        if proof_image:
            for s in sc["scenes"]:
                if s.get("proof"):
                    s["proof"]["image"] = str(pathlib.Path(proof_image).resolve())
        else:
            for s in sc["scenes"]:
                s.pop("proof", None)  # proof only from a supplied real image
        sc.setdefault("cta_shown", "LINK" if gated else "")
        (folder / "script.json").write_text(json.dumps(sc, ensure_ascii=False, indent=2), encoding="utf-8")

        # 2 Compliance agent: a block stops the run
        comp = agents.compliance_agent(sc)
        if comp["verdict"] != "pass":
            raise agents.Blocked("; ".join(comp["reasons"]))

        # 3 Voice agent
        voice_res = _step("voice", lambda: agents.voice_agent(sc, folder, mock), log)
        # 4 Render agent
        _step("render", lambda: agents.render_agent(sc, voice_res, folder), log)
        # 5 Quality agent
        quality = _step("quality", lambda: agents.quality_agent(sc, folder, voice_res, mock), log)
        if not quality["pass"]:
            bad = [f"{k}: {v['detail']}" for k, v in quality["checks"].items() if not v["pass"]]
            raise StepFailed("quality", "; ".join(bad))
        # 6 Caption agent, then compliance again on caption + on-screen text
        caption = _step("caption", lambda: agents.caption_agent(sc, source_name or (source or "")[:80]), log)
        full = dict(sc, caption=caption["caption"])
        cc = agents.compliance_agent(full, caption=True)
        comp = {"script": comp, "caption": cc}
        if cc["verdict"] != "pass":
            raise agents.Blocked("caption: " + "; ".join(cc["reasons"]))
        res = agents.packager_agent(folder, sc, voice_res, caption, comp, quality, "PASS", "all checks passed")
    except agents.Blocked as exc:
        res = agents.packager_agent(folder, sc, voice_res, caption, comp, quality, "FAIL", f"compliance blocked: {exc}")
    except StepFailed as exc:
        res = agents.packager_agent(folder, sc, voice_res, caption, comp, quality, "FAIL", f"{exc.step}: {exc.reason}")
    except Exception as exc:  # never crash a daily run
        traceback.print_exc()
        res = agents.packager_agent(folder, sc, voice_res, caption, comp, quality, "FAIL", f"unexpected: {exc}")
    log(f"  -> {res['status']}: {res['reason']}")
    return res


def auto_items(n: int = 3, date: str | None = None) -> list[dict]:
    """Pick today's topics from live research: the weekday format first, then news-jacks within 24 hours."""
    import research
    cands = research.collect()
    news = [c for c in cands if c.get("kind") == "news"][:n] or cands[:n]
    items = []
    for i, c in enumerate(news[:n]):
        src = f'{c["title"]}\nPublisher: {c["source"]}\nPublished: {str(c.get("published",""))[:10]}\n{c.get("summary","")}'
        items.append({"topic": c["title"], "source": src, "source_name": c["source"],
                      "fmt": "news_24h" if i else None})
    return items


def run_daily(items: list[dict], out_root=None, mock: bool = False, date: str | None = None, log=print) -> dict:
    """Make every item unattended, one folder each, and write a summary of what passed, failed and why."""
    date = date or dt.date.today().isoformat()
    results = []
    for k, it in enumerate(items, 1):
        log(f"\n=== {k}/{len(items)} ===")
        try:
            r = make_reel(**{**it, "out_root": out_root, "mock": mock, "date": date, "log": log})
        except Exception as exc:
            r = {"status": "FAIL", "reason": f"could not start: {exc}", "folder": ""}
        sc = it.get("script")
        label = it.get("topic") or (sc.get("title") if isinstance(sc, dict) else str(sc)[:60])
        results.append({"input": label, **r})
    root = pathlib.Path(out_root or OUT) / date
    root.mkdir(parents=True, exist_ok=True)
    lines = [f"# Daily run {date}", "", f"Passed: {sum(r['status'] == 'PASS' for r in results)} / {len(results)}", ""]
    for r in results:
        lines.append(f"- {r['status']}: {r['input']} -> {r['reason']}  ({r['folder']})")
    (root / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    log("\n" + "\n".join(lines))
    return {"results": results, "summary": str(root / "summary.md")}
