"""macOS implementation of the Platform seam.

Prefers deterministic, scriptable mechanisms over pixel-clicking:
`open -a` to launch apps, `open <uri>` for deep links, and pynput for
keystroke injection into the focused app.
"""

from __future__ import annotations

import difflib
import os
import subprocess
import time
from pathlib import Path

from .base import ActionError, Platform

# How long a scan of the app folders stays fresh. Short enough that an app you
# install mid-session is recognized within a minute, with no restart needed.
_APP_CACHE_TTL_S = 60.0

# Where macOS keeps applications. We scan these (one level deep, plus the
# Utilities subfolder) so Jarvis knows what's actually installed.
_APP_DIRS = [
    "/Applications",
    "/Applications/Utilities",
    "/System/Applications",
    "/System/Applications/Utilities",
    os.path.expanduser("~/Applications"),
]

# Spoken folder/location names -> filesystem path.
_LOCATIONS = {
    "home": "~",
    "desktop": "~/Desktop",
    "documents": "~/Documents",
    "downloads": "~/Downloads",
    "pictures": "~/Pictures",
    "movies": "~/Movies",
    "music": "~/Music",
    "applications": "/Applications",
    "library": "~/Library",
    "trash": "~/.Trash",
    "icloud": "~/Library/Mobile Documents/com~apple~CloudDocs",
    "icloud drive": "~/Library/Mobile Documents/com~apple~CloudDocs",
}

# Substrings that mean macOS blocked us for lack of permission.
_PERM_HINTS = ("not allowed", "assistive access", "1002", "-1743", "not authorized")


class MacOSPlatform(Platform):
    name = "macos"

    def __init__(self) -> None:
        self._apps_cache: list[str] = []
        self._apps_scanned_at: float = 0.0

    def open_app(self, app: str) -> None:
        # `open -a` resolves the app by display name and is a no-op friendly
        # way to both launch and focus an already-running app.
        result = subprocess.run(
            ["open", "-a", app], capture_output=True, text=True
        )
        if result.returncode != 0:
            err = (result.stderr or "").strip()
            if "Unable to find application" in err:
                raise ActionError(f"I couldn't find an app called {app}.")
            raise ActionError(err or f"I couldn't open {app}.")

    def open_uri(self, uri: str) -> None:
        result = subprocess.run(["open", uri], capture_output=True, text=True)
        if result.returncode != 0:
            raise ActionError((result.stderr or "").strip() or f"I couldn't open {uri}.")

    def open_location(self, target: str) -> str:
        path = self._resolve_location(target)
        result = subprocess.run(["open", str(path)], capture_output=True, text=True)
        if result.returncode != 0:
            err = (result.stderr or "").strip()
            raise ActionError(err or f"I couldn't find {target}.")
        # Friendly label: keep ~ for home-relative paths.
        home = str(Path.home())
        shown = str(path).replace(home, "~", 1)
        return shown

    def close_window(self) -> None:
        # System Events keystroke = Cmd-W on the frontmost app. Reliable and
        # works in any app, including Finder windows.
        self.run_applescript(
            'tell application "System Events" to keystroke "w" using {command down}'
        )

    def quit_app(self, app: str) -> None:
        resolved = self.resolve_app(app)
        try:
            self.run_applescript(f'tell application "{resolved}" to quit')
        except ActionError as exc:
            raise ActionError(f"I couldn't quit {resolved}: {exc}") from exc

    def run_applescript(self, script: str) -> str:
        result = subprocess.run(
            ["osascript", "-e", script], capture_output=True, text=True
        )
        if result.returncode != 0:
            err = (result.stderr or "").strip()
            low = err.lower()
            if any(hint in low for hint in _PERM_HINTS):
                raise ActionError(
                    "macOS is blocking me from controlling other apps. Open System "
                    "Settings, Privacy & Security, and turn me on under both "
                    "Accessibility and Automation, then try again."
                )
            raise ActionError(err or "AppleScript failed.")
        return (result.stdout or "").strip()

    def run_shell(self, command: str) -> str:
        # zsh is the macOS default; capture both streams for the brain to read.
        result = subprocess.run(
            ["/bin/zsh", "-lc", command], capture_output=True, text=True, timeout=120
        )
        out = (result.stdout or "") + (result.stderr or "")
        out = out.strip()
        if result.returncode != 0:
            return out or f"Command exited with status {result.returncode}."
        return out or "Done."

    def set_volume(self, level: int) -> None:
        level = max(0, min(100, int(level)))
        self.run_applescript(f"set volume output volume {level}")

    def type_text(self, text: str) -> None:
        controller = self._keyboard_controller()
        controller.type(text)

    def press_keys(self, keys: list[str]) -> None:
        from pynput.keyboard import Controller, Key

        controller = Controller()
        resolved = [self._resolve_key(k, Key) for k in keys]
        # Press modifiers/keys down in order, then release in reverse.
        for key in resolved:
            controller.press(key)
        for key in reversed(resolved):
            controller.release(key)

    # -- app / location discovery ---------------------------------------

    def installed_apps(self) -> list[str]:
        """Installed app display names, re-scanned periodically.

        Cached for a short TTL so we don't hit the filesystem on every command,
        but fresh enough that an app you install mid-session is picked up without
        a restart. Pass nothing to use the cache; it self-refreshes when stale.
        """
        now = time.monotonic()
        if self._apps_cache and (now - self._apps_scanned_at) < _APP_CACHE_TTL_S:
            return self._apps_cache
        names: set[str] = set()
        for d in _APP_DIRS:
            try:
                for entry in os.scandir(d):
                    if entry.name.endswith(".app"):
                        names.add(entry.name[:-4])
            except (FileNotFoundError, NotADirectoryError, PermissionError):
                continue
        self._apps_cache = sorted(names)
        self._apps_scanned_at = now
        return self._apps_cache

    def resolve_app(self, name: str, aliases: dict | None = None) -> str:
        """Best-effort map a spoken app name to a real installed app name.

        Order: explicit alias -> exact (case-insensitive) -> fuzzy match against
        installed apps. Falls back to a title-cased guess so `open -a` can still try.
        """
        raw = (name or "").strip()
        key = raw.lower()
        aliases = aliases or {}
        if key in aliases:
            return aliases[key]

        apps = self.installed_apps()
        lower_map = {a.lower(): a for a in apps}
        if key in lower_map:
            return lower_map[key]

        # Substring hit (e.g. "chrome" -> "Google Chrome", "code" -> "Visual Studio Code").
        contains = [a for a in apps if key and key in a.lower()]
        if contains:
            return min(contains, key=len)

        # Fuzzy fallback for mis-hearings ("note" -> "Notes").
        close = difflib.get_close_matches(key, list(lower_map), n=1, cutoff=0.7)
        if close:
            return lower_map[close[0]]

        return raw.title() if raw else raw

    @staticmethod
    def _resolve_location(target: str) -> Path:
        raw = (target or "").strip()
        key = raw.lower().removesuffix(" folder").removesuffix(" directory").strip()
        if key in _LOCATIONS:
            return Path(_LOCATIONS[key]).expanduser()
        # Treat anything path-like as a literal path.
        if raw.startswith("~") or raw.startswith("/"):
            return Path(raw).expanduser()
        # Last resort: a name relative to home (e.g. a project folder).
        return Path("~").expanduser() / raw

    # -- internals -------------------------------------------------------

    @staticmethod
    def _keyboard_controller():
        # Imported lazily so importing this module never requires pynput
        # (and the Accessibility permission) to be present, e.g. in tests.
        from pynput.keyboard import Controller

        return Controller()

    @staticmethod
    def _resolve_key(name: str, key_enum):
        """Map a friendly key name to a pynput key or literal character."""
        aliases = {
            "cmd": "cmd",
            "command": "cmd",
            "ctrl": "ctrl",
            "control": "ctrl",
            "alt": "alt",
            "option": "alt",
            "shift": "shift",
            "enter": "enter",
            "return": "enter",
            "tab": "tab",
            "esc": "esc",
            "escape": "esc",
            "space": "space",
            "delete": "backspace",
            "backspace": "backspace",
        }
        key = aliases.get(name.lower(), name.lower())
        if hasattr(key_enum, key):
            return getattr(key_enum, key)
        return key  # single literal character
