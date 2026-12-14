#!/bin/bash
# Stop Atlas from starting at login. Does not delete anything else.
for LABEL in com.desk-companion.app com.desk-companion.jarvis; do # the second is the earlier name
  launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
  rm -f "$HOME/Library/LaunchAgents/$LABEL.plist"
done
echo "Autostart removed."
