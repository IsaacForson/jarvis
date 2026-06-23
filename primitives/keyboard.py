"""Keyboard primitives: type text / press key combinations into the focused app."""

from __future__ import annotations

import random

from core.context import Context


def type_text(ctx: Context, text: str) -> str:
    ctx.platform.type_text(text)
    return random.choice(["Typed it out.", "Done, that's in.", "There you go."])


def press_keys(ctx: Context, keys: list[str]) -> str:
    ctx.platform.press_keys(keys)
    return f"Pressed {'+'.join(keys)}."
