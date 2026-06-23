"""Abstract OS interface.

Every OS-specific behavior hides behind this seam so the rest of Jarvis never
branches on the operating system. Phase 0 only needs three methods; the wider
toolbox (run_applescript, run_powershell, system.volume, ...) lands in later
phases by extending this contract.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class ActionError(Exception):
    """An action failed with a message that is safe to speak to the user verbatim."""


class Platform(ABC):
    """The OS capabilities the action layer is allowed to use."""

    name: str = "abstract"

    @abstractmethod
    def open_app(self, app: str) -> None:
        """Launch an installed application by its OS-level name."""

    @abstractmethod
    def open_uri(self, uri: str) -> None:
        """Open a URL or deep-link URI with the default handler."""

    @abstractmethod
    def type_text(self, text: str) -> None:
        """Type text into the currently focused application."""

    @abstractmethod
    def press_keys(self, keys: list[str]) -> None:
        """Press a key combination (e.g. ["cmd", "s"]) into the focused app."""

    # -- richer native control (concrete defaults; OSes override) ----------

    def installed_apps(self) -> list[str]:
        """Names of applications actually installed on this machine."""
        return []

    def resolve_app(self, name: str, aliases: dict | None = None) -> str:
        """Map a spoken app name to a real app name (alias lookup by default)."""
        aliases = aliases or {}
        raw = (name or "").strip()
        return aliases.get(raw.lower(), raw)

    def open_location(self, target: str) -> str:
        """Open a folder / file location (e.g. ~/Downloads) in the file manager.

        Returns the human-friendly path that was opened.
        """
        raise ActionError("Opening folders isn't available on this platform.")

    def close_window(self) -> None:
        """Close the frontmost window of the active app."""
        raise ActionError("Window control isn't available on this platform.")

    def quit_app(self, app: str) -> None:
        """Quit an application by name."""
        raise ActionError("Quitting apps isn't available on this platform.")

    def run_applescript(self, script: str) -> str:
        """Run an AppleScript and return its stdout (macOS superpower)."""
        raise ActionError("AppleScript isn't available on this platform.")

    def run_shell(self, command: str) -> str:
        """Run a shell command and return combined output."""
        raise ActionError("Shell isn't wired on this platform.")

    def set_volume(self, level: int) -> None:
        """Set system output volume (0-100)."""
        raise ActionError("Volume control isn't available on this platform.")
