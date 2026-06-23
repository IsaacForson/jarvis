"""OS seam: pick the right Platform implementation for the host."""

from __future__ import annotations

import sys

from .base import Platform


def get_platform() -> Platform:
    """Return the Platform implementation for the current OS."""
    if sys.platform == "darwin":
        from .macos import MacOSPlatform

        return MacOSPlatform()
    if sys.platform.startswith("win"):
        from .windows import WindowsPlatform

        return WindowsPlatform()
    raise RuntimeError(f"Unsupported platform: {sys.platform!r}")


__all__ = ["Platform", "get_platform"]
