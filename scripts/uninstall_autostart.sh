#!/bin/zsh
# Stop Jarvis, remove the login auto-start, and delete the clickable app.

LABEL="com.isaacforson.jarvis"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
APP="$HOME/Applications/Jarvis.app"
UID_NUM="$(id -u)"

echo "Stopping and removing the LaunchAgent..."
launchctl bootout "gui/$UID_NUM/$LABEL" 2>/dev/null || true
rm -f "$PLIST"

echo "Removing $APP"
rm -rf "$APP"

echo "Done. Jarvis will no longer start at login. (Run it manually with: python main.py)"
