#!/bin/bash
# Runs the whole daily pipeline with no human steps:
# research -> pick 3 topics (teaching = next Zero to 100 day) -> scripts -> ElevenLabs voice -> videos -> final check.
cd "$(dirname "$0")" || exit 1
source .venv/bin/activate 2>/dev/null
mkdir -p logs
python run_daily.py >> "logs/daily_$(date +%F).log" 2>&1
