#!/bin/bash
# Stores your Slack token in the macOS Keychain so Atlas can send messages.
# Run this yourself in Terminal. The token is typed hidden and never printed or written to a file.
#   ./set-slack-token.sh          store/replace the token
#   ./set-slack-token.sh --remove delete it
set -e
SERVICE="desk-companion-slack"
if [ "$1" = "--remove" ]; then
  security delete-generic-password -s "$SERVICE" >/dev/null 2>&1 && echo "Token removed." || echo "No token was stored."
  exit 0
fi
echo "Paste your Slack token (starts with xoxb- or xoxp-). Nothing will be shown as you type."
read -r -s -p "Token: " TOKEN
echo
case "$TOKEN" in
  xoxb-*|xoxp-*) ;;
  *) echo "That does not look like a Slack token (expected xoxb-... or xoxp-...). Nothing was stored."; exit 1 ;;
esac
security add-generic-password -U -a "$USER" -s "$SERVICE" -w "$TOKEN" >/dev/null
unset TOKEN
echo "Saved to your Keychain. Restart Atlas, then try: send a Slack message to someone@company.com saying hello."
