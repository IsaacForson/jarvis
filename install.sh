#!/bin/zsh
# One-command setup for Jarvis on a fresh Mac.
#
#   git clone <repo> Jarvis && cd Jarvis && ./install.sh
#
# Does the required work automatically (Python venv, deps, wake-word models,
# clickable app) and tells you about the optional extras (Ollama brain, Piper
# voice) at the end. Safe to re-run.

set -e

DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

say() { print -P "%F{cyan}==>%f $*"; }
warn() { print -P "%F{yellow}!!%f $*"; }

# --- 0. Sanity: macOS only (Phase 0 is mac-only) ---------------------------
if [[ "$(uname)" != "Darwin" ]]; then
  warn "Jarvis currently only runs on macOS. Aborting."
  exit 1
fi

# --- 1. Python 3.11 --------------------------------------------------------
PY311="$(command -v python3.11 || true)"
if [[ -z "$PY311" ]]; then
  if command -v brew >/dev/null 2>&1; then
    say "Installing Python 3.11 via Homebrew..."
    brew install python@3.11
    PY311="$(command -v python3.11 || echo /opt/homebrew/bin/python3.11)"
  else
    warn "Python 3.11 not found and Homebrew isn't installed."
    warn "Install Homebrew (https://brew.sh) then 'brew install python@3.11', or"
    warn "install Python 3.11 from https://www.python.org/downloads/ and re-run."
    exit 1
  fi
fi
say "Using Python: $PY311 ($($PY311 --version))"

# --- 2. ffmpeg (audio decode; nice to have) --------------------------------
if ! command -v ffmpeg >/dev/null 2>&1; then
  if command -v brew >/dev/null 2>&1; then
    say "Installing ffmpeg via Homebrew..."
    brew install ffmpeg || warn "ffmpeg install failed; continuing (mic capture still works)."
  else
    warn "ffmpeg not found (optional). Install with 'brew install ffmpeg' if audio issues arise."
  fi
fi

# --- 3. Virtualenv + Python deps -------------------------------------------
if [[ ! -x "$DIR/.venv/bin/python" ]]; then
  say "Creating virtualenv at .venv ..."
  "$PY311" -m venv .venv
fi
say "Installing Python dependencies (this can take a few minutes)..."
"$DIR/.venv/bin/python" -m pip install --upgrade pip >/dev/null
"$DIR/.venv/bin/python" -m pip install -r requirements.txt

# --- 4. Wake-word models (required, or Jarvis crashes on first listen) -----
say "Downloading wake-word models..."
"$DIR/.venv/bin/python" -c "import openwakeword.utils as u; u.download_models()"

# --- 5. Build the clickable app --------------------------------------------
say "Building the clickable Jarvis.app ..."
"$DIR/scripts/make_app.sh" "$HOME/Applications" >/dev/null

# --- Done: explain optional extras -----------------------------------------
print ""
say "Core install complete. Jarvis.app is in ~/Applications (open it / drag to Dock)."
print ""
print -P "%F{green}Before first use:%f"
print "  1. Grant macOS permissions (Jarvis can't hear/act without these):"
print "       System Settings -> Privacy & Security -> Microphone, Accessibility, Automation"
print "       and enable Jarvis (and your terminal, if running from there)."
print ""
print -P "%F{green}Optional, for the full experience:%f"
print "  - Smart 'do anything' brain (otherwise only open/type/search work):"
print "       brew install ollama && brew services start ollama"
print "       ollama pull qwen2.5:7b-instruct   # then set brain.ollama_model in config.yaml"
print "       (or set brain.use_ollama: false in config.yaml to skip it)"
print "  - Nicer neural voice (otherwise it uses the built-in macOS voice):"
print "       see the 'Piper TTS voice' steps in README.md"
print ""
print -P "%F{green}Start it:%f  open ~/Applications/Jarvis.app   then say \"Hey Jarvis\""
