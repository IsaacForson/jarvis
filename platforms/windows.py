"""Windows implementation stub (Phase 7).

Kept as a placeholder so the OS seam stays honest and cross-platform from the
start. Phase 7 fills these in with `start`, PowerShell, pywinauto, and
ms-settings: URIs.
"""

from __future__ import annotations

from .base import Platform


class WindowsPlatform(Platform):
    name = "windows"

    def open_app(self, app: str) -> None:
        raise NotImplementedError("Windows support arrives in Phase 7")

    def open_uri(self, uri: str) -> None:
        raise NotImplementedError("Windows support arrives in Phase 7")

    def type_text(self, text: str) -> None:
        raise NotImplementedError("Windows support arrives in Phase 7")

    def press_keys(self, keys: list[str]) -> None:
        raise NotImplementedError("Windows support arrives in Phase 7")
