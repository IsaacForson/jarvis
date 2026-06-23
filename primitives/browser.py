"""Browser subsystem (Playwright) - the highest-leverage primitive.

Drives a persistent, headed Chrome profile so logins, cookies, and a real
fingerprint persist across sessions (less automation detection, and Widevine for
streaming sites). All methods run on the agent's worker thread, which is where
the controller is created.

Heavy imports are lazy so importing this module (and the registry) never starts
a browser - that only happens on first real use.
"""

from __future__ import annotations

import os
from urllib.parse import quote_plus

from core.context import Context
from platforms.base import ActionError

_MAX_TEXT = 6000


class BrowserController:
    def __init__(self, config: dict) -> None:
        self.cfg = (config.get("browser") or {})
        self._pw = None
        self._ctx = None
        self._page = None

    def _ensure(self):
        if self._page is not None:
            return self._page
        try:
            from playwright.sync_api import sync_playwright
        except Exception as exc:  # pragma: no cover - import guard
            raise ActionError("The browser engine isn't installed.") from exc

        self._pw = sync_playwright().start()
        user_data = os.path.expanduser(self.cfg.get("profile_dir", "~/.jarvis/chrome-profile"))
        os.makedirs(user_data, exist_ok=True)
        headless = bool(self.cfg.get("headless", False))
        channel = self.cfg.get("channel", "chrome") or None
        args = ["--start-maximized"]
        try:
            self._ctx = self._pw.chromium.launch_persistent_context(
                user_data_dir=user_data, headless=headless, channel=channel, args=args
            )
        except Exception:
            # Fall back to Playwright's bundled Chromium if real Chrome is absent.
            self._ctx = self._pw.chromium.launch_persistent_context(
                user_data_dir=user_data, headless=headless, args=args
            )
        self._page = self._ctx.pages[0] if self._ctx.pages else self._ctx.new_page()
        return self._page

    def goto(self, url: str) -> str:
        page = self._ensure()
        page.goto(url, wait_until="domcontentloaded", timeout=30000)
        return f"Opened {page.title() or url}."

    def fill(self, selector: str, text: str) -> str:
        page = self._ensure()
        page.fill(selector, text, timeout=15000)
        return f"Filled {selector}."

    def click(self, selector: str) -> str:
        page = self._ensure()
        page.click(selector, timeout=15000)
        return f"Clicked {selector}."

    def read(self) -> str:
        page = self._ensure()
        try:
            text = page.inner_text("body", timeout=10000)
        except Exception:
            text = page.content()
        text = " ".join(text.split())
        return text[:_MAX_TEXT] if text else "(no readable text)"

    def play_first_youtube(self, query: str) -> str:
        page = self._ensure()
        page.goto(
            "https://www.youtube.com/results?search_query=" + quote_plus(query),
            wait_until="domcontentloaded",
            timeout=30000,
        )
        try:
            page.click("a#video-title", timeout=10000)
            return f"Playing the top YouTube result for {query}."
        except Exception:
            return f"Showed YouTube results for {query}; couldn't auto-click the first video."

    def media_play_pause(self) -> str:
        page = self._ensure()
        page.keyboard.press("k")  # YouTube play/pause; falls back to space
        return "Toggled playback."

    def close(self) -> None:
        try:
            if self._ctx is not None:
                self._ctx.close()
        finally:
            if self._pw is not None:
                self._pw.stop()
            self._pw = self._ctx = self._page = None


# -- primitive wrappers -------------------------------------------------------


def browser_open(ctx: Context, url: str) -> str:
    return ctx.browser().goto(url)


def web_search(ctx: Context, query: str) -> str:
    return ctx.browser().goto("https://www.google.com/search?q=" + quote_plus(query))


def youtube_search(ctx: Context, query: str) -> str:
    return ctx.browser().goto(
        "https://www.youtube.com/results?search_query=" + quote_plus(query)
    )


def youtube_play(ctx: Context, query: str) -> str:
    return ctx.browser().play_first_youtube(query)


def browser_fill(ctx: Context, selector: str, text: str) -> str:
    return ctx.browser().fill(selector, text)


def browser_click(ctx: Context, selector: str) -> str:
    return ctx.browser().click(selector)


def browser_read(ctx: Context) -> str:
    return ctx.browser().read()


def media_play_pause(ctx: Context) -> str:
    return ctx.browser().media_play_pause()
