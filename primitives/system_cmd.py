"""System / native automation primitives.

`run_applescript` is the macOS long-tail superpower (drive Notes, Mail,
Messages, Music, System Events, ...). `run_shell` is gated: it is flagged risky
(confirmed) AND screened against a denylist of catastrophic patterns.
"""

from __future__ import annotations

import re

from core.context import Context
from platforms.base import ActionError

# Patterns we refuse to run even if confirmed - last-resort guardrail.
_SHELL_DENY = [
    r"\brm\s+-rf\s+/(?:\s|$)",
    r"\brm\s+-rf\s+~(?:/\s*)?$",
    r":\(\)\s*\{\s*:\|:&\s*\}\s*;",  # fork bomb
    r"\bmkfs\b",
    r"\bdd\s+if=.*of=/dev/",
    r">\s*/dev/sd",
    r"\bsudo\b\s+rm\b",
]


def run_applescript(ctx: Context, script: str) -> str:
    out = ctx.platform.run_applescript(script)
    return out or "Done."


def run_shell(ctx: Context, command: str) -> str:
    denylist = list(_SHELL_DENY)
    denylist += (ctx.config.get("safety") or {}).get("shell_denylist", []) or []
    for pat in denylist:
        if re.search(pat, command):
            raise ActionError("That command looks dangerous, so I won't run it.")
    return ctx.platform.run_shell(command)


def set_volume(ctx: Context, level: int) -> str:
    ctx.platform.set_volume(int(level))
    return f"Set volume to {int(level)} percent."
