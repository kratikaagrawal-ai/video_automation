# video_creation: daily finance reels

Makes three vertical reels a day for MySamriddhi:

1. **teaching**: the next topic from the "Zero to 100" list (`series.json`)
2. **news**: the most exciting real finance or trading news of the day
3. **trending**: something trending, explained in the simplest way

```
research -> Claude picks 3 topics -> Claude writes scripts -> rule-based safety scan
  -> ElevenLabs voice-over -> timing from the audio -> scenes drawn + video built
  -> final check (code + Claude looks at the frames) -> report
```

## One-time setup (Mac)

```bash
brew install ffmpeg
cd ~/Desktop/video_creation
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

Put your logo (transparent PNG) at `assets/logo.png`. Without it the brand name is shown as text.

Keys (add to `~/.zshrc`, never put them in files in this folder):

```bash
export ELEVENLABS_API_KEY="..."
export ELEVENLABS_VOICE_ID="..."        # your Hindi female voice
export ANTHROPIC_API_KEY="..."          # optional, see below
```

Claude access: with `ANTHROPIC_API_KEY` set, the Anthropic API is used (billed per use). Without
it, the `claude` command (Claude Code, signed in with your Claude account) is used.

## Run

```bash
python run_daily.py --mock              # offline test: fake news, beep audio. Try this first.
python run_daily.py                     # the real thing, writes output/<today>/
python run_daily.py --only news         # one reel
python run_daily.py --stop-after scripts   # review scripts before spending ElevenLabs credits
```

Each reel ends up in `output/<date>/<type>/`: `video.mp4`, `cover_9x16.png`, `cover_4x5.png`,
`caption.txt`, `script.json`, `narration.txt`, `report.json`. `output/<date>/summary.md` lists all three.

## Your own audio instead of ElevenLabs

Save your audio as `output/<date>/<type>/voice.mp3` (the narration text is in `narration.txt`) and run
again. Existing audio is always reused. The same goes for `script.json`: edit it and re-run, and the
script is not rewritten.

## What the final check does

- Code: video size, audio present, length 30-65 s, loudness, and the rule-based safety scan again.
- Claude: reads the script and six frames, flags advice or return promises, invented facts, Hindi
  mistakes, cut-off text, a wrong CTA.
- `report.json` says PASS or NEEDS FIX. Always watch the video once with sound before posting. Anything
  in `facts_to_verify` should be checked against the news source.

## Look and feel

Navy grid background, yellow title pills, numbered cards, logo top-right, disclaimer at the bottom, end
card with the comment keyword. All in `render.py` (CSS at the top). Comment keywords are in `config.py`.
The teaching reel is marked done in `series.json` only when its check passes.

## Not built yet

Background music and the "Candle Buddy" mascot (add images to `render.py`), automatic posting, and
running on a schedule (use `launchd` or cron on the Mac once you trust the output).

## API keys (ElevenLabs)
Copy `.env.example` to `.env` in this folder and paste your keys:

    ELEVENLABS_API_KEY=...
    ELEVENLABS_VOICE_ID=...

`.env` is gitignored. Never paste keys into code or share the file.

## 30-day "Zero to 100" series
The 30 topics and lesson plans are stored in `series.json`.

    python make_series.py --next          # next day not made yet
    python make_series.py --day 2
    python make_series.py --days 2-5
    python make_series.py --all
    python make_series.py --day 2 --mock  # offline test

Output goes to `output/series/dayNN/video.mp4`. Order: script -> ElevenLabs voice first -> video built around the audio -> check.
Put the Samriddhi logo in `logo/` (already included).

## Fully automatic daily run
    ./run_daily.sh            # one command does everything, no steps from you
    ./install_schedule.sh     # runs it by itself every day at 08:00 (Mac must be on or wake up)
It researches the news, picks the 3 topics (teaching = next Zero to 100 day from series.json), writes scripts,
makes the ElevenLabs voice, builds the videos, checks them, and marks the series day done only if the check PASSES.
Watch the output once before posting. Logs: logs/daily_DATE.log

## Interactive start
    python start.py          # asks "Which day is today?", searches Chrome/YouTube + news, avoids repeating earlier days

## Voice from ElevenLabs Producer (browser, your logged-in account)
The API voice is not as good as Producer, so `run_daily.py` / `start.py` now make the voice through the browser:
`voice_producer.py` pastes the script (hook tags, pauses, "Devi" voice on Eleven v4) into Producer, waits for the audio,
downloads it as `my_voice.mp3` in the video folder, and the video is built around it.

    python voice_producer.py --login                 # once: log in to ElevenLabs in the window that opens
    python voice_producer.py output/<date>/<type>    # voice only, for an existing script.json

Producer uses ElevenLabs credits (about 2,000 per voice). If the account is out of credits it stops and falls back to the API
voice with a note in the report; it never pays or upgrades. `VOICE_SOURCE=api` in `.env` turns the browser step off.
