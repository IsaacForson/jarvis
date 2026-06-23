"""Primitives + orchestrator dispatch + macOS command construction (mocked)."""

import pytest

import primitives
from core import orchestrator
from core.brain import ToolCall
from core.context import Context
from platforms.base import Platform


class FakePlatform(Platform):
    """Records calls instead of touching the real OS."""

    name = "fake"

    def __init__(self):
        self.calls = []

    def open_app(self, app):
        self.calls.append(("open_app", app))

    def open_uri(self, uri):
        self.calls.append(("open_uri", uri))

    def type_text(self, text):
        self.calls.append(("type_text", text))

    def press_keys(self, keys):
        self.calls.append(("press_keys", tuple(keys)))


def _ctx(platform=None, config=None):
    return Context(platform=platform or FakePlatform(), config=config or {})


def test_open_app_dispatches_to_platform():
    ctx = _ctx()
    result = orchestrator.execute(ToolCall("open_app", {"app": "Spotify"}), ctx)
    assert result.ok
    assert ctx.platform.calls == [("open_app", "Spotify")]


def test_open_uri_dispatches_to_platform():
    ctx = _ctx()
    result = orchestrator.execute(ToolCall("open_uri", {"uri": "https://x.com"}), ctx)
    assert result.ok
    assert ctx.platform.calls == [("open_uri", "https://x.com")]


def test_type_text_dispatches_to_platform():
    ctx = _ctx()
    result = orchestrator.execute(ToolCall("type_text", {"text": "hello"}), ctx)
    assert result.ok
    assert result.message  # friendly, non-empty confirmation
    assert ctx.platform.calls == [("type_text", "hello")]


def test_noop_returns_not_ok_with_reply():
    result = orchestrator.execute(ToolCall("noop", reply="nope"), _ctx())
    assert not result.ok
    assert result.message == "nope"


def test_unknown_tool_is_handled():
    result = orchestrator.execute(ToolCall("frobnicate", {}), _ctx())
    assert not result.ok


def test_confirm_gate_denies_without_confirmer():
    ctx = _ctx()
    primitives.REGISTRY["risky_demo"] = primitives.Primitive(
        name="risky_demo",
        fn=lambda ctx: "ran",
        description="demo",
        risky=True,
    )
    try:
        result = orchestrator.execute(ToolCall("risky_demo", {}), ctx, confirmer=None)
        assert not result.ok
        result2 = orchestrator.execute(
            ToolCall("risky_demo", {}), ctx, confirmer=lambda prompt: True
        )
        assert result2.ok
    finally:
        primitives.REGISTRY.pop("risky_demo", None)


def test_shell_is_risky_and_gated():
    ctx = _ctx()
    # No confirmer -> denied, never reaches the platform.
    result = orchestrator.execute(ToolCall("run_shell", {"command": "echo hi"}), ctx)
    assert not result.ok
    assert "won't" in result.message.lower()


class _FakeProc:
    def __init__(self, returncode=0, stderr=""):
        self.returncode = returncode
        self.stderr = stderr


def test_macos_builds_open_commands(monkeypatch):
    from platforms.macos import MacOSPlatform

    recorded = []

    def fake_run(cmd, *args, **kwargs):
        recorded.append(cmd)
        return _FakeProc(returncode=0)

    monkeypatch.setattr("platforms.macos.subprocess.run", fake_run)
    mac = MacOSPlatform()
    mac.open_app("Visual Studio Code")
    mac.open_uri("https://github.com")
    assert recorded == [
        ["open", "-a", "Visual Studio Code"],
        ["open", "https://github.com"],
    ]


def test_macos_missing_app_raises_friendly_error(monkeypatch):
    from platforms.base import ActionError
    from platforms.macos import MacOSPlatform

    monkeypatch.setattr(
        "platforms.macos.subprocess.run",
        lambda *a, **k: _FakeProc(returncode=1, stderr="Unable to find application named 'Foo'"),
    )
    mac = MacOSPlatform()
    with pytest.raises(ActionError) as exc:
        mac.open_app("Foo")
    assert "couldn't find an app called Foo" in str(exc.value)


def test_orchestrator_speaks_action_error():
    class BadPlatform(FakePlatform):
        def open_app(self, app):
            from platforms.base import ActionError

            raise ActionError(f"I couldn't find an app called {app}.")

    result = orchestrator.execute(ToolCall("open_app", {"app": "Nope"}), _ctx(BadPlatform()))
    assert not result.ok
    assert result.message == "I couldn't find an app called Nope."
    assert "That failed" not in result.message
