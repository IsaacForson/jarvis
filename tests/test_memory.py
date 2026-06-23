"""Conversation memory: buffering, bounding, clearing, and agent integration."""

import json

from core.agent import Agent
from core.context import Context
from core.memory import Memory


def test_memory_records_and_returns_history():
    m = Memory(max_turns=5)
    m.add_turn("open notes", "Opened Notes.")
    hist = m.history()
    assert hist == [
        {"role": "user", "content": "open notes"},
        {"role": "assistant", "content": "Opened Notes."},
    ]


def test_memory_is_bounded():
    m = Memory(max_turns=2)
    for i in range(5):
        m.add_turn(f"u{i}", f"a{i}")
    hist = m.history()
    assert len(hist) == 4  # 2 turns * 2 messages
    assert hist[0]["content"] == "u3"  # oldest kept


def test_memory_clear():
    m = Memory()
    m.add_turn("hi", "hello")
    m.clear()
    assert m.history() == []


def test_memory_persists_to_disk(tmp_path):
    path = str(tmp_path / "mem.json")
    m1 = Memory(path=path)
    m1.add_turn("open notes", "Opened Notes.")
    # A fresh instance (simulating restart) reloads the saved turns.
    m2 = Memory(path=path)
    assert m2.history() == [
        {"role": "user", "content": "open notes"},
        {"role": "assistant", "content": "Opened Notes."},
    ]


def test_persisted_memory_is_bounded(tmp_path):
    path = str(tmp_path / "mem.json")
    m1 = Memory(max_turns=2, path=path)
    for i in range(5):
        m1.add_turn(f"u{i}", f"a{i}")
    m2 = Memory(max_turns=2, path=path)
    assert len(m2.history()) == 4
    assert m2.history()[0]["content"] == "u3"


def test_clear_wipes_disk(tmp_path):
    path = str(tmp_path / "mem.json")
    m1 = Memory(path=path)
    m1.add_turn("hi", "hello")
    m1.clear()
    assert Memory(path=path).history() == []


class _FakeClient:
    def __init__(self):
        self.last_messages = None

    def chat(self, model, messages, format, options, keep_alive=None):
        self.last_messages = messages
        return {"message": {"role": "assistant", "content": json.dumps({"final": "Sure."})}}


def test_agent_includes_history_and_records_turn():
    mem = Memory()
    mem.add_turn("write a haiku to /tmp/h.txt", "Wrote the haiku.")
    agent = Agent(Context(platform=None, config={"brain": {}}), memory=mem)
    agent._client = _FakeClient()

    reply = agent.handle("now read it back")

    # Prior turn was fed to the model before the new user message.
    contents = [m["content"] for m in agent._client.last_messages]
    assert "Wrote the haiku." in contents
    assert contents[-1] == "now read it back"
    # The new turn was recorded.
    assert reply == "Sure."
    assert mem.history()[-1] == {"role": "assistant", "content": "Sure."}
