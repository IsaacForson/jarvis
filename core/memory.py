"""Conversation memory for Jarvis.

A bounded buffer of recent user/assistant turns, fed back to the agent so it can
handle follow-ups ("now make it bold", "open it", "do that again"). Only the
clean spoken turns are kept - not the intermediate tool observations - so prompts
stay small.

When given a `path`, memory is persisted to disk: it loads on startup and saves
on every change, so Jarvis remembers across sleep and restarts. The buffer stays
bounded, so the file never grows without limit.
"""

from __future__ import annotations

import json
import os
from collections import deque


class Memory:
    def __init__(self, max_turns: int = 12, path: str | None = None) -> None:
        # Each turn is a user message and an assistant message, so x2.
        self._messages: deque[dict] = deque(maxlen=max(1, max_turns) * 2)
        self.path = os.path.expanduser(path) if path else None
        self._load()

    def add_user(self, text: str) -> None:
        if text:
            self._messages.append({"role": "user", "content": text})
            self._save()

    def add_assistant(self, text: str) -> None:
        if text:
            self._messages.append({"role": "assistant", "content": text})
            self._save()

    def add_turn(self, user_text: str, assistant_text: str) -> None:
        self.add_user(user_text)
        self.add_assistant(assistant_text)

    def history(self) -> list[dict]:
        """Prior conversation messages, oldest first."""
        return list(self._messages)

    def clear(self) -> None:
        self._messages.clear()
        self._save()

    # -- persistence ------------------------------------------------------

    def _load(self) -> None:
        if not self.path:
            return
        try:
            with open(self.path, "r") as fh:
                data = json.load(fh)
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            return
        if isinstance(data, list):
            for m in data[-self._messages.maxlen :]:
                if isinstance(m, dict) and m.get("role") and m.get("content"):
                    self._messages.append({"role": m["role"], "content": m["content"]})

    def _save(self) -> None:
        if not self.path:
            return
        try:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)
            with open(self.path, "w") as fh:
                json.dump(list(self._messages), fh)
        except OSError:
            pass
