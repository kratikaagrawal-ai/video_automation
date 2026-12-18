#!/bin/bash
# Installs a macOS schedule: runs run_daily.sh every day at 08:00.
# If the Mac was asleep at that time, macOS runs it when the Mac wakes up.
# Remove it later with:  launchctl unload ~/Library/LaunchAgents/com.mysamriddhi.videos.plist
DIR="$(cd "$(dirname "$0")" && pwd)"
PLIST="$HOME/Library/LaunchAgents/com.mysamriddhi.videos.plist"
chmod +x "$DIR/run_daily.sh"
mkdir -p "$DIR/logs"
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>com.mysamriddhi.videos</string>
<key>ProgramArguments</key><array><string>/bin/bash</string><string>$DIR/run_daily.sh</string></array>
<key>StartCalendarInterval</key><dict><key>Hour</key><integer>8</integer><key>Minute</key><integer>0</integer></dict>
<key>EnvironmentVariables</key><dict><key>PATH</key><string>/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin</string></dict>
<key>StandardErrorPath</key><string>$DIR/logs/launchd_err.log</string>
</dict></plist>
PL
launchctl unload "$PLIST" 2>/dev/null
launchctl load "$PLIST" && echo "Scheduled: every day at 08:00. Logs in $DIR/logs/"
