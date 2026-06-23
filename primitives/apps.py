"""App / window / location primitives."""

from __future__ import annotations

import random

from core.context import Context


def _aliases(ctx: Context) -> dict:
    return (ctx.config.get("brain") or {}).get("app_aliases", {}) or {}


def open_app(ctx: Context, app: str) -> str:
    resolved = ctx.platform.resolve_app(app, _aliases(ctx))
    ctx.platform.open_app(resolved)
    return random.choice([
        f"Here's {resolved}.",
        f"Got {resolved} open for you.",
        f"{resolved}, coming up.",
        f"There we go - {resolved}.",
    ])


def open_uri(ctx: Context, uri: str) -> str:
    ctx.platform.open_uri(uri)
    return random.choice([
        f"Pulling up {uri}.",
        f"Here you go - {uri}.",
        f"Opening {uri} now.",
    ])


def open_location(ctx: Context, target: str) -> str:
    shown = ctx.platform.open_location(target)
    return random.choice([
        f"Here's {shown}.",
        f"Opened {shown} for you.",
        f"There you go - {shown}.",
    ])


def close_window(ctx: Context) -> str:
    ctx.platform.close_window()
    return random.choice(["Closed it.", "Done, window's gone.", "Closed that for you."])


def quit_app(ctx: Context, app: str) -> str:
    resolved = ctx.platform.resolve_app(app, _aliases(ctx))
    ctx.platform.quit_app(resolved)
    return random.choice([f"Quit {resolved}.", f"Shut down {resolved}.", f"{resolved}'s closed."])
