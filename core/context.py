"""Execution context handed to every primitive.

Bundles the things a primitive might need - the OS platform, config, and a lazily
created browser controller - so the toolbox has one uniform call signature:

    primitive.fn(ctx, **args) -> str
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from platforms.base import Platform


@dataclass
class Context:
    platform: Platform
    config: dict = field(default_factory=dict)
    _browser: Any = None

    def browser(self):
        """Lazily start and return the shared browser controller."""
        if self._browser is None:
            from primitives.browser import BrowserController

            self._browser = BrowserController(self.config)
        return self._browser

    def close(self) -> None:
        if self._browser is not None:
            try:
                self._browser.close()
            finally:
                self._browser = None
