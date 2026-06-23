"""File primitives (cross-platform via pathlib).

Reads are safe; writes/moves/deletes are destructive and flagged risky in the
registry so the safety gate confirms them first.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from core.context import Context
from platforms.base import ActionError

_MAX_READ = 20_000  # chars returned to the brain, to keep prompts bounded


def _resolve(path: str) -> Path:
    return Path(path).expanduser()


def read_file(ctx: Context, path: str) -> str:
    p = _resolve(path)
    if not p.is_file():
        raise ActionError(f"No file at {path}.")
    text = p.read_text(errors="replace")
    if len(text) > _MAX_READ:
        return text[:_MAX_READ] + f"\n... (truncated, {len(text)} chars total)"
    return text or "(empty file)"


def write_file(ctx: Context, path: str, content: str) -> str:
    p = _resolve(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content)
    return f"Wrote {len(content)} characters to {p}."


def append_file(ctx: Context, path: str, content: str) -> str:
    p = _resolve(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as fh:
        fh.write(content)
    return f"Appended to {p}."


def move_path(ctx: Context, src: str, dst: str) -> str:
    s, d = _resolve(src), _resolve(dst)
    if not s.exists():
        raise ActionError(f"Nothing to move at {src}.")
    shutil.move(str(s), str(d))
    return f"Moved {s} to {d}."


def delete_path(ctx: Context, path: str) -> str:
    p = _resolve(path)
    if not p.exists():
        raise ActionError(f"Nothing to delete at {path}.")
    if p.is_dir():
        shutil.rmtree(p)
    else:
        p.unlink()
    return f"Deleted {p}."


def list_dir(ctx: Context, path: str = ".") -> str:
    p = _resolve(path)
    if not p.is_dir():
        raise ActionError(f"No folder at {path}.")
    entries = sorted(e.name + ("/" if e.is_dir() else "") for e in p.iterdir())
    return "\n".join(entries) if entries else "(empty folder)"
