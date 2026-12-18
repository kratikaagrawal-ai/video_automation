# Reel Maker

One command turns a topic or a ready script into a finished MySamriddhi reel folder, with no hand editing.
Seven agents run in order, each with its own instruction file in `agents/`: **Script, Compliance, Voice, Render, Quality, Caption, Packager**.
The orchestrator (`pipeline.py`) retries a failed step once and stops with the reason. A compliance block is never retried.
It never posts anything. Its only outside calls are the Claude model and ElevenLabs text-to-speech.

## Set up
1. `pip install -r requirements.txt` and `python -m playwright install chromium` (or have Google Chrome installed).
2. `ffmpeg` and `ffprobe` on your PATH.
3. Copy `.env.example` to `.env` and fill it in. Keys come from environment settings only; `.env` is gitignored.
   - `ELEVENLABS_API_KEY`, `ELEVENLABS_VOICE_ID` (the house voice). Text-to-speech only.
   - `RA_REG_LINE` your SEBI RA registration line (required for RA Explains and any research claim; the tool blocks without it).
   - Claude: either the `claude` command or `ANTHROPIC_API_KEY`.

## Run
    python -m reel_maker make --topic "Bank locker rules" --format hidden_rule
    python -m reel_maker make --topic "RBI keeps repo rate" --source article.txt --source-name "RBI press release"
    python -m reel_maker make --script my_script.json        # skips the Script agent, runs every check after it
    python -m reel_maker make --script voice_script.txt      # plain text: only split into scenes, wording kept
    python -m reel_maker make --topic "..." --proof-image rbi_circular.png   # adds an animated screen-proof scene
    python -m reel_maker daily --auto                        # researches today's news and makes 3 reels, unattended
    python -m reel_maker daily --file items.json             # [{"topic":".."},{"script":".."}, ...]
    python -m reel_maker test                                # compliance exam
    add --mock to any command for an offline test with fake data and beep audio

From Python: `from reel_maker import make_reel, run_daily`.

If no format is given, it uses the first-two-weeks plan from the research scan (Mon hidden rule, Tue build in public, Wed scam alert,
Thu RA explains, Fri quote card, Sat hidden rule as the one gated lead magnet, Sun news) and `news_24h` whenever a news source is supplied.

Each reel folder: `reel.mp4, script.json, voice.mp3, word_timings.json, caption.txt, compliance.json, quality.json, result.json` (PASS or FAIL with the reason).
A daily run also writes `summary.md`.

## The checks
- **Compliance** (code first, then an AI reviewer; unsure or error = block): tips, buy/sell/hold calls, price targets, return or P&L figures,
  guarantees, named-stock actions, a changed or missing disclaimer, research claims without the RA line. Runs again on the caption.
- **Quality**: 30-45 s, 1080x1920, captions in sync, no text under Instagram's buttons (measured in a browser), on-screen text matches the script,
  hook number on screen from frame one, no shot still for more than 3 s.

## Add a template
Add an entry to `TEMPLATES` in `templates.py` (label, accent colour, scene range, guide) and, if it needs a new on-screen part, a visual field in
`../render.py` plus a line about it in `agents/visuals_reference.md`. Re-run `python -m reel_maker make --mock --format <id>`.

## Training the agents
Edit the agent's file in `agents/` (add a good or bad example) and re-run the tests. For compliance, add the failing script to
`tests/compliance_set.json` and run `python -m reel_maker test`.

## Not done here / needs you
See the notes in the pull request: the 3 sample reels, the bank locker gold example, the real ElevenLabs run, the RA line, proof screenshots.

## Strict QA (shared by every video)
`qa.py` holds 17 small reusable checks. Each video type is only a profile (which limits apply), so there is no separate test code per video.
Any single mismatch raises an ALERT: a banner in the terminal, a line in `output/ALERTS.log`, a Mac notification, `qa_report.json` in the
video's folder, and the video is marked NEEDS FIX / FAIL.
Re-test any finished folder: `python qa.py output/series/day02`.
`python -m reel_maker test` runs the compliance exam and the QA self-test, which tampers with a finished video (shortened, quiet, edited script,
swapped voice, wrong comment word, deleted frame, injected advice, removed audio...) and checks that each one raises an alert.
