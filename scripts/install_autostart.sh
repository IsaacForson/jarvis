#!/bin/zsh
# Make Jarvis "always available like Siri" on macOS:
#   1. installs a LaunchAgent so Jarvis starts at login and relaunches on crash
#   2. builds a clickable ~/Applications/Jarvis.app to start it on demand
# Re-runnable: it cleanly replaces any previous install.

set -e

LABEL="com.isaacforson.jarvis"
DIR="$(cd "$(dirname "$0")/.." && pwd)"
LAUNCHER="$DIR/scripts/jarvis-launch.sh"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
LOG_DIR="$HOME/.jarvis"
APP="$HOME/Applications/Jarvis.app"
UID_NUM="$(id -u)"

mkdir -p "$LOG_DIR" "$HOME/Library/LaunchAgents" "$HOME/Applications"
chmod +x "$LAUNCHER"

echo "Writing LaunchAgent -> $PLIST"
cat > "$PLIST" <<PLIST_EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>$LABEL</string>
    <key>ProgramArguments</key>
    <array>
        <string>$LAUNCHER</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <dict>
        <key>SuccessfulExit</key>
        <false/>
    </dict>
    <key>ProcessType</key>
    <string>Interactive</string>
    <key>StandardOutPath</key>
    <string>$LOG_DIR/jarvis.out.log</string>
    <key>StandardErrorPath</key>
    <string>$LOG_DIR/jarvis.err.log</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>PATH</key>
        <string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
    </dict>
</dict>
</plist>
PLIST_EOF

echo "Building clickable app -> $APP"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS"
cat > "$APP/Contents/Info.plist" <<APP_PLIST_EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key>
    <string>Jarvis</string>
    <key>CFBundleDisplayName</key>
    <string>Jarvis</string>
    <key>CFBundleIdentifier</key>
    <string>$LABEL.app</string>
    <key>CFBundleVersion</key>
    <string>1.0</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleExecutable</key>
    <string>Jarvis</string>
    <key>LSUIElement</key>
    <true/>
</dict>
</plist>
APP_PLIST_EOF

cat > "$APP/Contents/MacOS/Jarvis" <<APP_EXEC_EOF
#!/bin/zsh
# Start Jarvis if it isn't already running (the single-instance lock makes a
# duplicate harmless either way). Prefers the LaunchAgent if installed.
if launchctl print "gui/$UID_NUM/$LABEL" >/dev/null 2>&1; then
  launchctl kickstart "gui/$UID_NUM/$LABEL"
else
  exec "$LAUNCHER"
fi
APP_EXEC_EOF
chmod +x "$APP/Contents/MacOS/Jarvis"

echo "Loading the LaunchAgent..."
launchctl bootout "gui/$UID_NUM/$LABEL" 2>/dev/null || true
launchctl bootstrap "gui/$UID_NUM" "$PLIST"
launchctl kickstart -k "gui/$UID_NUM/$LABEL"

echo ""
echo "Done. Jarvis now starts automatically at login and is running now."
echo "  - Look for the menu-bar icon (J)."
echo "  - Start manually any time: open ~/Applications/Jarvis.app"
echo "  - Quit it from its menu-bar Quit item (it won't relaunch until next login)."
echo "  - Logs: $LOG_DIR/jarvis.out.log and jarvis.err.log"
echo "  - Remove autostart: scripts/uninstall_autostart.sh"
