"""One way to talk to Claude, three ways to run it.

  ANTHROPIC_API_KEY set  -> Anthropic API (billed per use, can run unattended)
  no key                 -> the `claude` CLI (Claude Code, uses your Claude login)
  VC_MOCK=1              -> canned answers, for testing the pipeline offline
"""
from __future__ import annotations
import base64
import json
import os
import re
import subprocess

import requests

import config


class LLMError(RuntimeError):
    pass


def backend() -> str:
    if os.environ.get("VC_MOCK"):
        return "mock"
    if os.environ.get("VC_BACKEND") in ("cli", "api"):
        return os.environ["VC_BACKEND"]
    # Her subscription login folder exists -> use it, even if an API key is lying around.
    if os.path.isdir(os.path.expanduser(os.environ.get("VC_CLAUDE_DIR", "~/.claude-videos"))):
        return "cli"
    if os.environ.get("ANTHROPIC_API_KEY"):
        return "api"
    return "cli"


def ask(prompt: str, images: list[str] | None = None, max_tokens: int = 4000) -> str:
    b = backend()
    if b == "mock":
        import mock_data
        return mock_data.answer(prompt)
    if b == "api":
        return _api(prompt, images or [], max_tokens)
    return _cli(prompt, images or [])


def _api(prompt: str, images: list[str], max_tokens: int) -> str:
    content = []
    for p in images:
        with open(p, "rb") as fh:
            data = base64.b64encode(fh.read()).decode()
        content.append({"type": "image",
                        "source": {"type": "base64", "media_type": "image/png", "data": data}})
    content.append({"type": "text", "text": prompt})
    r = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers={"x-api-key": os.environ["ANTHROPIC_API_KEY"],
                 "anthropic-version": "2023-06-01",
                 "content-type": "application/json"},
        json={"model": config.CLAUDE_MODEL, "max_tokens": max_tokens,
              "messages": [{"role": "user", "content": content}]},
        timeout=240,
    )
    if r.status_code != 200:
        raise LLMError(f"Anthropic API {r.status_code}: {r.text[:300]}")
    return "".join(b.get("text", "") for b in r.json().get("content", []))


def _cli(prompt: str, images: list[str]) -> str:
    print("    (asking Claude via the claude command... usually 30-90 s; set ANTHROPIC_API_KEY in .env for a faster route)", flush=True)
    def run(p: str, extra: list[str]) -> subprocess.CompletedProcess:
        # Pin the model: her CLI may default to some other model (e.g. a Groq one) that Claude Code rejects.
        model = os.environ.get("CLAUDE_CLI_MODEL", "sonnet")
        # Run the CLI on her own subscription login: drop any ANTHROPIC_* / Groq overrides from the environment.
        env = {k: v for k, v in os.environ.items() if not k.startswith("ANTHROPIC_")}
        # A separate config folder keeps her router settings (~/.claude, Groq) out of this tool.
        cdir = os.path.expanduser(os.environ.get("VC_CLAUDE_DIR", "~/.claude-videos"))
        if os.path.isdir(cdir):
            env["CLAUDE_CONFIG_DIR"] = cdir
        return subprocess.run(["claude", "-p", p, "--model", model, *extra], capture_output=True,
                              text=True, timeout=300, env=env)
    if images:
        listing = "\n".join(images)
        p2 = (prompt + "\n\nLook at these image files with the Read tool before answering:\n"
              + listing)
        res = run(p2, ["--allowedTools", "Read"])
        if res.returncode == 0 and res.stdout.strip():
            return res.stdout
        # Fall back to a text-only review rather than failing the whole run.
        prompt += "\n\n(Frames could not be attached; review the text only and say so.)"
    res = run(prompt, [])
    if res.returncode != 0 or not res.stdout.strip():
        raise LLMError(f"claude CLI failed: {(res.stderr or res.stdout)[:300]}")
    return res.stdout


def extract_json(text: str) -> dict:
    s, e = text.find("{"), text.rfind("}")
    if s < 0 or e < s:
        raise LLMError("no JSON object in the model's answer")
    return json.loads(text[s:e + 1])


def ask_json(prompt: str, images: list[str] | None = None, retries: int = 1) -> dict:
    last = None
    for _ in range(retries + 1):
        raw = ask(prompt, images)
        try:
            return extract_json(raw)
        except (LLMError, json.JSONDecodeError) as exc:
            last = exc
            prompt += "\n\nYour last answer was not valid JSON. Reply with ONE JSON object only."
    raise LLMError(f"could not get valid JSON: {last}")
