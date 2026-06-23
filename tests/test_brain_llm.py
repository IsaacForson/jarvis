"""Brain LLM path: deterministic still wins; LLM handles tools + conversation."""

from pathlib import Path

import yaml

from core import brain, orchestrator
from core.brain import ToolCall

CONFIG = yaml.safe_load((Path(__file__).parents[1] / "config.yaml").read_text())


def test_deterministic_wins_without_calling_llm(monkeypatch):
    """Common 'open X' must not pay the LLM round-trip even when use_ollama is on."""
    called = {"n": 0}

    def boom(text, config):
        called["n"] += 1
        return ToolCall(tool="say", reply="should not happen")

    monkeypatch.setattr(brain, "_route_with_ollama", boom)
    cfg = {**CONFIG, "brain": {**CONFIG["brain"], "use_ollama": True}}

    call = brain.route("open spotify", cfg)
    assert call.tool == "open_app"
    assert called["n"] == 0


def test_llm_used_for_freeform(monkeypatch):
    cfg = {**CONFIG, "brain": {**CONFIG["brain"], "use_ollama": True}}
    monkeypatch.setattr(
        brain,
        "_route_with_ollama",
        lambda text, config: ToolCall(tool="say", reply="It's sunny."),
    )
    call = brain.route("what's the weather like", cfg)
    assert call.tool == "say"
    assert call.reply == "It's sunny."


def test_llm_disabled_falls_back_to_noop():
    cfg = {**CONFIG, "brain": {**CONFIG["brain"], "use_ollama": False}}
    call = brain.route("tell me a joke", cfg)
    assert call.tool == "noop"


def test_toolcall_from_llm_action():
    call = brain._toolcall_from_llm(
        {"tool": "open_app", "args": {"app": "Notes"}, "say": "Opening Notes."}
    )
    assert call.tool == "open_app"
    assert call.args == {"app": "Notes"}


def test_toolcall_from_llm_conversation():
    call = brain._toolcall_from_llm({"tool": "none", "say": "Hello there."})
    assert call.tool == "say"
    assert call.reply == "Hello there."


def test_toolcall_from_llm_unknown_tool_becomes_say():
    call = brain._toolcall_from_llm({"tool": "frobnicate", "say": "Hmm."})
    assert call.tool == "say"


def test_orchestrator_speaks_say_as_success():
    from core.context import Context

    result = orchestrator.execute(ToolCall("say", reply="Sure thing."), Context(platform=None))
    assert result.ok
    assert result.message == "Sure thing."
