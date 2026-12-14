#!/bin/bash
# Start Atlas automatically when you log in to your Mac (he greets you when it is ready).
#   ./install-autostart.sh      install
#   ./uninstall-autostart.sh    remove
# Installs a per-user LaunchAgent only; nothing system-wide. It does not restart him if you quit him.
set -e
LABEL="com.desk-companion.app"
OLD_LABEL="com.desk-companion.jarvis"
APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
ELECTRON="$APP_DIR/node_modules/electron/dist/Electron.app/Contents/MacOS/Electron"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
LOG="$HOME/Library/Logs/desk-companion.log"

[ -x "$ELECTRON" ] || { echo "Electron not found at $ELECTRON. Run 'npm install' in $APP_DIR first."; exit 1; }
mkdir -p "$HOME/Library/LaunchAgents" "$HOME/Library/Logs"

# replace a login item installed under the earlier name
launchctl bootout "gui/$(id -u)/$OLD_LABEL" 2>/dev/null || true
rm -f "$HOME/Library/LaunchAgents/$OLD_LABEL.plist"

cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>$ELECTRON</string><string>$APP_DIR</string></array>
  <key>WorkingDirectory</key><string>$APP_DIR</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><false/>
  <key>ProcessType</key><string>Interactive</string>
  <key>StandardOutPath</key><string>$LOG</string>
  <key>StandardErrorPath</key><string>$LOG</string>
  <key>EnvironmentVariables</key>
  <dict><key>PATH</key><string>/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin</string></dict>
</dict>
</plist>
EOF

plutil -lint "$PLIST" >/dev/null
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "Installed. Atlas will start at your next login (log: $LOG)."
echo "Start him right now with:  launchctl kickstart gui/$(id -u)/$LABEL"
echo "Turn the spoken greeting off: set \"greet\": false in $(cd "$APP_DIR/.." && pwd)/data/profile.json"
