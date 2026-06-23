"""brain.route(): spoken phrases map to the right structured ToolCall."""

from pathlib import Path

import pytest
import yaml

from core import brain

CONFIG = yaml.safe_load((Path(__file__).parents[1] / "config.yaml").read_text())
# These tests exercise the deterministic router in isolation; keep them hermetic
# (no live LLM). The Ollama path is covered with mocks in test_brain_llm.py.
CONFIG.setdefault("brain", {})["use_ollama"] = False


@pytest.mark.parametrize(
    "phrase, tool, key, value",
    [
        ("open VS Code", "open_app", "app", "Visual Studio Code"),
        ("Open vscode", "open_app", "app", "Visual Studio Code"),
        ("launch Spotify", "open_app", "app", "Spotify"),
        ("open the terminal", "open_app", "app", "Terminal"),
        ("open the notes app", "open_app", "app", "Notes"),
        ("can you open Slack for me", "open_app", "app", "Slack"),
        ("pull up Chrome", "open_app", "app", "Google Chrome"),
        ("open https://github.com", "open_uri", "uri", "https://github.com"),
        ("go to github.com", "open_uri", "uri", "https://github.com"),
        ("visit example.org", "open_uri", "uri", "https://example.org"),
        ("type hello world", "type_text", "text", "hello world"),
        ("open downloads", "open_location", "target", "downloads"),
        ("open the downloads folder", "open_location", "target", "downloads folder"),
        ("open my desktop", "open_location", "target", "desktop"),
        ("quit Safari", "quit_app", "app", "Safari"),
        ("close Chrome", "quit_app", "app", "Google Chrome"),
    ],
)
def test_route_maps_phrase(phrase, tool, key, value):
    call = brain.route(phrase, CONFIG)
    assert call.tool == tool
    assert call.args[key] == value


@pytest.mark.parametrize(
    "phrase",
    ["close", "close it", "close the window", "close this folder", "close tab"],
)
def test_close_window_phrases(phrase):
    assert brain.route(phrase, CONFIG).tool == "close_window"


def test_unknown_command_is_noop_with_reply():
    call = brain.route("do a backflip", CONFIG)
    assert call.tool == "noop"
    assert call.reply


@pytest.mark.parametrize("phrase", ["run the tests", "start a timer", "play some music"])
def test_task_verbs_do_not_blindly_open_apps(phrase):
    # "run"/"start"/"play" are tasks for Phase 1 skills, not app launches.
    assert brain.route(phrase, CONFIG).tool == "noop"


def test_empty_transcript_is_noop():
    call = brain.route("   ", CONFIG)
    assert call.tool == "noop"


def test_unknown_app_passes_cleaned_name_through():
    # Resolution against installed apps happens in the platform layer at runtime,
    # so the router just forwards the cleaned spoken name.
    call = brain.route("open photoshop", CONFIG)
    assert call.tool == "open_app"
    assert call.args["app"] == "photoshop"
