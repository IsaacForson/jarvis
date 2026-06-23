#!/bin/zsh
# Launches Jarvis using the project's virtualenv. Resolves its own location so
# it keeps working if you move the project. Used by both the LaunchAgent
# (login auto-start) and the clickable Jarvis.app.

DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$DIR" || exit 1

PY="$DIR/.venv/bin/python"
if [[ ! -x "$PY" ]]; then
  echo "No virtualenv at $PY. Create it with: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt" >&2
  exit 1
fi

exec "$PY" "$DIR/main.py"
