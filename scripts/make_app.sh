#!/bin/zsh
# Build a clickable Jarvis.app you can launch from Finder, Spotlight, Launchpad,
# or the Dock - no terminal, no login auto-start. Re-runnable.
#
#   ./scripts/make_app.sh            # -> ~/Applications/Jarvis.app
#   ./scripts/make_app.sh /Applications   # install for all users (may need sudo)

set -e

LABEL="com.isaacforson.jarvis"
DIR="$(cd "$(dirname "$0")/.." && pwd)"
LAUNCHER="$DIR/scripts/jarvis-launch.sh"
ICON="$DIR/assets/Jarvis.icns"
DEST="${1:-$HOME/Applications}"
APP="$DEST/Jarvis.app"
UID_NUM="$(id -u)"

mkdir -p "$DEST"
chmod +x "$LAUNCHER"

# Generate the icon on the fly if it's missing (uses the project's venv AppKit).
if [[ ! -f "$ICON" && -x "$DIR/.venv/bin/python" ]]; then
  "$DIR/.venv/bin/python" "$DIR/scripts/make_icon.py" >/dev/null 2>&1 || true
fi

echo "Building clickable app -> $APP"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"

ICON_KEY=""
if [[ -f "$ICON" ]]; then
  cp "$ICON" "$APP/Contents/Resources/Jarvis.icns"
  ICON_KEY="    <key>CFBundleIconFile</key>
    <string>Jarvis</string>"
fi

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
    <key>CFBundleShortVersionString</key>
    <string>1.0</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleExecutable</key>
    <string>Jarvis</string>
$ICON_KEY
    <key>LSUIElement</key>
    <true/>
</dict>
</plist>
APP_PLIST_EOF

cat > "$APP/Contents/MacOS/Jarvis" <<APP_EXEC_EOF
#!/bin/zsh
# Start Jarvis. If the login auto-start LaunchAgent is installed, (re)kick it so
# we don't fight over the mic; otherwise launch directly. The single-instance
# lock makes a double-launch harmless either way.
osascript -e 'display notification "Warming up - say \"Hey Jarvis\" in a moment." with title "Jarvis" sound name ""' >/dev/null 2>&1 || true
if launchctl print "gui/$UID_NUM/$LABEL" >/dev/null 2>&1; then
  launchctl kickstart "gui/$UID_NUM/$LABEL"
else
  exec "$LAUNCHER"
fi
APP_EXEC_EOF
chmod +x "$APP/Contents/MacOS/Jarvis"

# Nudge Finder/LaunchServices to pick up the new icon immediately.
touch "$APP"
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$APP" >/dev/null 2>&1 || true

echo "Done. Open it with:  open \"$APP\""
echo "Tip: drag $APP into your Dock to keep it one click away."
