"""Agent loop tool dispatch + tool schema + file/system primitives."""

import json

import primitives
from core import orchestrator
from core.agent import Agent, _action, _final_text, _parse_json
from core.brain import ToolCall
from core.context import Context


class RecordingPlatform:
    name = "rec"

    def __init__(self):
        self.shell = []
        self.scripts = []

    def run_shell(self, command):
        self.shell.append(command)
        return "shell-output"

    def run_applescript(self, script):
        self.scripts.append(script)
        return "script-output"


def test_tool_schemas_cover_registry():
    schemas = primitives.tool_schemas()
    names = {s["function"]["name"] for s in schemas}
    assert {"open_app", "run_shell", "write_file", "youtube_play"} <= names
    for s in schemas:
        assert s["type"] == "function"
        assert "parameters" in s["function"]


def test_parse_protocol_action_and_final():
    name, args = _action(_parse_json('{"action": "open_app", "args": {"app": "Notes"}}'))
    assert name == "open_app" and args == {"app": "Notes"}
    assert _final_text(_parse_json('{"final": "All done."}')) == "All done."
    # Unknown tool name is not treated as an action.
    name, _ = _action({"action": "frobnicate", "args": {}})
    assert name is None


def test_file_roundtrip(tmp_path):
    ctx = Context(platform=None, config={})
    f = tmp_path / "note.txt"
    r1 = orchestrator.execute(ToolCall("write_file", {"path": str(f), "content": "hi there"}), ctx)
    assert r1.ok
    r2 = orchestrator.execute(ToolCall("read_file", {"path": str(f)}), ctx)
    assert r2.ok and "hi there" in r2.message


def test_delete_requires_confirmation(tmp_path):
    ctx = Context(platform=None, config={})
    f = tmp_path / "x.txt"
    f.write_text("data")
    # No confirmer -> blocked, file remains.
    r = orchestrator.execute(ToolCall("delete_path", {"path": str(f)}), ctx)
    assert not r.ok
    assert f.exists()
    # With confirmer -> deleted.
    r2 = orchestrator.execute(ToolCall("delete_path", {"path": str(f)}), ctx, confirmer=lambda p: True)
    assert r2.ok and not f.exists()


def test_shell_denylist_blocks_dangerous():
    ctx = Context(platform=RecordingPlatform(), config={})
    r = orchestrator.execute(
        ToolCall("run_shell", {"command": "rm -rf /"}), ctx, confirmer=lambda p: True
    )
    assert not r.ok
    assert "dangerous" in r.message.lower()
    assert ctx.platform.shell == []  # never reached the platform


def test_shell_runs_when_confirmed_and_safe():
    ctx = Context(platform=RecordingPlatform(), config={})
    r = orchestrator.execute(
        ToolCall("run_shell", {"command": "echo hi"}), ctx, confirmer=lambda p: True
    )
    assert r.ok and r.message == "shell-output"
    assert ctx.platform.shell == ["echo hi"]


def test_agent_runs_tool_then_speaks():
    """Fake Ollama client: step 1 emits an action, step 2 emits a final reply."""
    ctx = Context(platform=RecordingPlatform(), config={"brain": {}})
    agent = Agent(ctx)

    class FakeClient:
        def __init__(self):
            self.n = 0

        def chat(self, model, messages, format, options, keep_alive=None):
            self.n += 1
            if self.n == 1:
                content = json.dumps({"action": "run_applescript", "args": {"script": "beep"}})
            else:
                content = json.dumps({"final": "Done that for you."})
            return {"message": {"role": "assistant", "content": content}}

    agent._client = FakeClient()
    reply = agent.handle("make a beep")
    assert reply == "Done that for you."
    assert ctx.platform.scripts == ["beep"]
