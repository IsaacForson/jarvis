"""The escalation ladder.

The orchestrator takes a ToolCall and walks the rungs, stopping at the first
that works:

    rung 1  fast skill        (Phase 1+, not yet registered)
    rung 2  compose primitive (Phase 0: dispatch to primitives.REGISTRY)
    rung 3  vision fallback   (Phase 6)
    rung 4  ask the human     (safety.confirm / rung-4 handoff)

Phase 0 implements rung 2 plus the safety gate. Unknown tools degrade to a
spoken "can't do that yet" rather than guessing.
"""

from __future__ import annotations

from dataclasses import dataclass

import primitives
from core import safety
from core.brain import ToolCall
from core.context import Context
from platforms.base import ActionError


@dataclass
class Result:
    ok: bool
    message: str


def execute(
    call: ToolCall,
    ctx: Context,
    confirmer: safety.Confirmer | None = None,
) -> Result:
    config = ctx.config or {}

    # A conversational reply from the brain (no action to take).
    if call.tool == "say":
        return Result(ok=True, message=call.reply or "Okay.")

    # A pure no-op (nothing matched and the LLM is off).
    if call.tool == "noop":
        return Result(ok=False, message=call.reply or "I can't do that yet.")

    primitive = primitives.get(call.tool)
    if primitive is None:
        return Result(ok=False, message=f"I don't have a tool called {call.tool}.")

    # Safety gate (rung 4): risky-by-registry, risky-by-call, or risky-by-config.
    must_confirm = (
        primitive.risky
        or call.risky
        or safety.needs_confirmation(call.tool, config)
    )
    if must_confirm and not safety.request_confirmation(_summarize(call), confirmer):
        return Result(ok=False, message="Okay, I won't do that.")

    try:
        message = primitive.fn(ctx, **call.args)
        return Result(ok=True, message=message)
    except ActionError as exc:
        # Already a user-facing, speakable message.
        return Result(ok=False, message=str(exc))
    except NotImplementedError as exc:
        return Result(ok=False, message=str(exc))
    except Exception as exc:  # surface failures aloud instead of crashing the loop
        return Result(ok=False, message=f"That failed: {exc}")


def _summarize(call: ToolCall) -> str:
    args = ", ".join(f"{k}={v}" for k, v in call.args.items())
    return f"{call.tool}({args})"
