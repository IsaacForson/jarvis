"""The generic toolbox the agent composes from.

Each primitive carries a JSON-schema description so the local LLM can call it as
a tool. Only genuinely destructive primitives are flagged `risky` (the safety
gate confirms those); everything else runs freely so Jarvis feels fluid.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from . import apps, browser, files, keyboard, system_cmd


def _schema(props: dict, required: list[str] | None = None) -> dict:
    return {
        "type": "object",
        "properties": props,
        "required": required or list(props.keys()),
    }


_STR = {"type": "string"}


@dataclass(frozen=True)
class Primitive:
    name: str
    fn: Callable[..., str]
    description: str
    parameters: dict = field(default_factory=lambda: _schema({}, []))
    risky: bool = False


REGISTRY: dict[str, Primitive] = {}


def _register(p: Primitive) -> None:
    REGISTRY[p.name] = p


# -- apps / windows / locations -----------------------------------------------
_register(Primitive("open_app", apps.open_app, "Launch or focus an installed application by name.",
                     _schema({"app": _STR})))
_register(Primitive("open_uri", apps.open_uri, "Open a URL or deep-link URI in the default handler.",
                     _schema({"uri": _STR})))
_register(Primitive("open_location", apps.open_location,
                     "Open a folder in Finder by name or path, e.g. 'Downloads', 'Desktop', or '~/projects'.",
                     _schema({"target": _STR})))
_register(Primitive("close_window", apps.close_window,
                     "Close the frontmost window of the active app (like Cmd-W).",
                     _schema({}, [])))
_register(Primitive("quit_app", apps.quit_app, "Quit/close an application entirely by name.",
                     _schema({"app": _STR})))

# -- keyboard -----------------------------------------------------------------
_register(Primitive("type_text", keyboard.type_text, "Type text into the currently focused application.",
                     _schema({"text": _STR})))
_register(Primitive("press_keys", keyboard.press_keys,
                     "Press a key combination into the focused app, e.g. ['cmd','s'].",
                     _schema({"keys": {"type": "array", "items": _STR}})))

# -- native automation --------------------------------------------------------
_register(Primitive("run_applescript", system_cmd.run_applescript,
                     "Run an AppleScript to control native macOS apps (Notes, Mail, Messages, "
                     "Music, System Events for menus/keys/windows). The main way to do native tasks.",
                     _schema({"script": _STR})))
_register(Primitive("run_shell", system_cmd.run_shell,
                     "Run a shell command and return its output. Use for git, builds, scripts.",
                     _schema({"command": _STR}), risky=True))
_register(Primitive("set_volume", system_cmd.set_volume, "Set system output volume (0-100).",
                     _schema({"level": {"type": "integer"}})))

# -- files --------------------------------------------------------------------
_register(Primitive("read_file", files.read_file, "Read and return the contents of a text file.",
                     _schema({"path": _STR})))
_register(Primitive("write_file", files.write_file,
                     "Create or overwrite a file with content (used to write code/docs).",
                     _schema({"path": _STR, "content": _STR})))
_register(Primitive("append_file", files.append_file, "Append content to a file.",
                     _schema({"path": _STR, "content": _STR})))
_register(Primitive("move_path", files.move_path, "Move or rename a file or folder.",
                     _schema({"src": _STR, "dst": _STR})))
_register(Primitive("delete_path", files.delete_path, "Delete a file or folder (irreversible).",
                     _schema({"path": _STR}), risky=True))
_register(Primitive("list_dir", files.list_dir, "List the entries in a folder.",
                     _schema({"path": _STR}, [])))

# -- browser ------------------------------------------------------------------
_register(Primitive("browser_open", browser.browser_open, "Open a URL in the controlled browser.",
                     _schema({"url": _STR})))
_register(Primitive("web_search", browser.web_search, "Search the web (Google) in the browser.",
                     _schema({"query": _STR})))
_register(Primitive("youtube_search", browser.youtube_search, "Search YouTube in the browser.",
                     _schema({"query": _STR})))
_register(Primitive("youtube_play", browser.youtube_play, "Search YouTube and play the top result.",
                     _schema({"query": _STR})))
_register(Primitive("browser_fill", browser.browser_fill, "Fill a form field by CSS selector.",
                     _schema({"selector": _STR, "text": _STR})))
_register(Primitive("browser_click", browser.browser_click, "Click an element by CSS selector.",
                     _schema({"selector": _STR})))
_register(Primitive("browser_read", browser.browser_read, "Read the visible text of the current page.",
                     _schema({}, [])))
_register(Primitive("media_play_pause", browser.media_play_pause, "Toggle play/pause on the current video.",
                     _schema({}, [])))


def get(name: str) -> Primitive | None:
    return REGISTRY.get(name)


def tool_schemas(names: list[str] | None = None) -> list[dict]:
    """Return Ollama-style tool schemas for the given primitives (or all)."""
    chosen = names or list(REGISTRY)
    out = []
    for name in chosen:
        p = REGISTRY.get(name)
        if p is None:
            continue
        out.append({
            "type": "function",
            "function": {
                "name": p.name,
                "description": p.description,
                "parameters": p.parameters,
            },
        })
    return out


__all__ = ["Primitive", "REGISTRY", "get", "tool_schemas"]
