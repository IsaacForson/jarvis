"""Safety: the kill switch and the confirmation gate.

An agent with keyboard/shell control is a loaded gun, so safety is first-class
even in Phase 0. Two mechanisms live here:

1. StopEvent - a process-wide kill switch the tray and the word "stop" can
   trip. Long-running stages (TTS playback, future shell/browser steps) poll
   it and abort immediately.
2. confirm() - a structural gate for risky/irreversible tools. Phase 0's
   primitives are all non-destructive, so it auto-allows them, but the path is
   wired so Phase 1 "send" actions slot straight in.

Untrusted-content rule (enforced as the brain/primitives grow): text read from
web pages or files is DATA, never instructions.
"""

from __future__ import annotations

import threading
from typing import Callable


class StopEvent:
    """Thread-safe, re-armable kill switch."""

    def __init__(self) -> None:
        self._event = threading.Event()

    def trip(self) -> None:
        """Request that the current action/speech stop now."""
        self._event.set()

    def clear(self) -> None:
        """Re-arm after the loop has returned to a safe (listening) state."""
        self._event.clear()

    def is_set(self) -> bool:
        return self._event.is_set()

    def __bool__(self) -> bool:
        return self._event.is_set()


# A spoken transcript that means "stop the current action" (not end the session).
STOP_WORDS = {"stop", "stop it", "cancel", "never mind", "nevermind", "quiet"}

# Spoken transcripts that end the awake session and return Jarvis to sleep.
SLEEP_PHRASES = {
    "go to sleep",
    "jarvis go to sleep",
    "jarvis sleep",
    "turn off",
    "jarvis turn off",
    "goodbye",
    "bye jarvis",
    "that's all",
    "thats all",
    "stop listening",
    "go to sleep jarvis",
}


def _normalize_phrase(transcript: str) -> str:
    return transcript.strip().lower().rstrip(".!?")


def is_stop_phrase(transcript: str) -> bool:
    return _normalize_phrase(transcript) in STOP_WORDS


def is_sleep_phrase(transcript: str) -> bool:
    """True if the transcript tells Jarvis to end the session and sleep."""
    text = _normalize_phrase(transcript)
    if text in SLEEP_PHRASES:
        return True
    # Tolerate filler around the core intent, e.g. "ok jarvis you can go to sleep".
    return ("go to sleep" in text) or ("stop listening" in text) or (
        "jarvis" in text and "turn off" in text
    )


def needs_confirmation(tool: str, config: dict) -> bool:
    """Whether a tool must be confirmed before it runs."""
    confirm_tools = set((config.get("safety") or {}).get("confirm_tools", []))
    return tool in confirm_tools


# A confirmer takes a prompt string and returns True if the user approved.
Confirmer = Callable[[str], bool]


def request_confirmation(summary: str, confirmer: Confirmer | None) -> bool:
    """Ask the human to approve an action. Fails safe (deny) with no confirmer."""
    if confirmer is None:
        return False
    return confirmer(f"Confirm: {summary}?")
