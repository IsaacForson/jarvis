# Jarvis (Phase 0 spike)

A local-first, voice-controlled assistant. This phase proves the loop and the *feel*:

```
wake word ("Hey Jarvis")  ->  streaming STT  ->  brain (router)  ->  primitive  ->  streaming TTS
```

**Done when:** you say "Hey Jarvis, open VS Code" and it opens the app and replies aloud, with a menu-bar tray and a "Stop" kill switch. Everything runs on-device.

> Working name only. "Jarvis" is Marvel IP; pick a distinct name before any public distribution.

---

## Architecture (decoupled concerns)

| Concern | Module(s) | Responsibility |
|---|---|---|
| Voice loop | `core/wake.py`, `core/stt.py`, `core/tts.py` | Hear, transcribe, speak |
| Brain | `core/brain.py` (fast router), `core/agent.py` (multi-step loop), `core/memory.py` | Route common commands instantly; compose tools for everything else; remember the session |
| Action layer | `core/orchestrator.py`, `core/context.py`, `primitives/`, `platforms/` | Execute via the escalation ladder |
| Safety | `core/safety.py` | Confirm gate for destructive tools + "Stop" kill switch |

### How it does "anything"

Common commands ("open X", "go to Y", "type Z") take an **instant deterministic
path**. Everything else goes to the **agent loop** (`core/agent.py`): the local
LLM thinks, calls a primitive, sees the result, calls another, and continues
until done, then speaks. A small toolbox composes into the long tail:

| Tool group | Primitives | Unlocks |
|---|---|---|
| Apps/web | `open_app`, `open_uri`, `web_search`, `youtube_search`, `youtube_play`, `browser_*` | Launching, searching, YouTube/movies, forms |
| Native macOS | `run_applescript` | Notes, Mail, Messages, Music, menus/keys/windows |
| System/shell | `run_shell` (confirmed), `set_volume` | Git, builds, scripts, volume |
| Files/code | `read_file`, `write_file`, `append_file`, `move_path`, `delete_path` (confirmed), `list_dir` | Writing/running code, file ops |
| Keyboard | `type_text`, `press_keys` | Driving any focused app |

**Safety:** only destructive/irreversible tools (`run_shell`, `delete_path`) are
gated - Jarvis asks out loud and waits for a spoken "yes". Dangerous shell
patterns (e.g. `rm -rf /`) are refused outright. Configure in `config.yaml`.

**Load-bearing seams:** OS-specific code hides behind `platforms/`; capability code behind `primitives/`. (Note: the package is `platforms/`, not `platform/`, to avoid shadowing Python's stdlib `platform` module.)

---

## Setup

### Quick install (new Mac)

On a fresh machine, clone the repo and run the bootstrapper. It installs Python
3.11 (via Homebrew if needed), the Python deps, the wake-word models, and builds
the clickable `~/Applications/Jarvis.app` — then prints the optional extras.

```bash
git clone <your-repo-url> Jarvis
cd Jarvis
./install.sh
```

When it finishes, grant the macOS permissions it lists, then open
`~/Applications/Jarvis.app` (or drag it to your Dock) and say "Hey Jarvis".

> The `.venv/`, models, and voices are **not** committed (see `.gitignore`), so
> the recipient must run `./install.sh` — you can't just copy the folder and run.

### Manual setup

Requires **Python 3.11** (the system 3.9 is too old for the ML stack) and Homebrew's `ffmpeg`.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 1. Download the wake-word models (one-time)

```bash
python -c "import openwakeword.utils as u; u.download_models()"
```

### 2. (Optional) Download a Piper TTS voice for nicer audio

Jarvis speaks out of the box using the built-in macOS `say` voice if no Piper
model is installed. For higher-quality neural speech, download a Piper voice:

```bash
mkdir -p voices
cd voices
curl -L -O https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/amy/medium/en_US-amy-medium.onnx
curl -L -O https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/amy/medium/en_US-amy-medium.onnx.json
cd ..
```

Point `tts.voice_model` in `config.yaml` at the `.onnx` you downloaded (default already matches the command above).

### 3. Local LLM brain (Ollama)

The brain uses a local model via [Ollama](https://ollama.com) for free-form
commands and conversation. Common commands ("open X", "type ...") still take an
instant deterministic path and skip the model.

```bash
brew install ollama
brew services start ollama          # persistent local server on :11434
ollama pull qwen2.5:7b-instruct     # or reuse any installed model
```

Set `brain.ollama_model` in `config.yaml` to a model you have (`ollama list`).
The agent loop uses a model-agnostic JSON protocol, so it works even with models
that lack Ollama's native tool API. `qwen-coder-7b` works well; for the best
multi-step behavior, `ollama pull qwen2.5:7b-instruct`. To run fully
offline/deterministic (no agent), set `brain.use_ollama: false`.

**Latency:** the model is preloaded at startup and kept resident
(`brain.keep_alive`), so after a one-time warm-up the agent responds quickly.
`num_ctx` / `num_predict` bound context and reply length.

**Memory:** Jarvis remembers recent turns and, with `brain.persist_memory: true`,
keeps them across sleep and restarts in `~/.jarvis/memory.json`. Say "forget
everything" to wipe it.

### 3b. Browser subsystem (Playwright)

The browser tools drive a persistent profile so logins and streaming persist.

```bash
playwright install chromium     # only if not using your real Chrome
```

By default `config.yaml` uses your real Google Chrome (`browser.channel: chrome`)
with a dedicated profile at `~/.jarvis/chrome-profile` (best for YouTube/movies,
since it has Widevine). Set `browser.channel: null` to use Playwright's bundled
Chromium instead.

### 4. Grant macOS permissions

Whatever runs `python` (your terminal app, or the bundled app later) needs:

- **Microphone** — wake word + STT capture.
- **Accessibility** — keystroke injection (`type_text`, `press_keys`) and the
  System Events keystrokes used by `close_window`.
- **Automation** — lets Jarvis tell other apps (System Events, Finder, etc.) what
  to do via AppleScript (`close_window`, `quit_app`, `run_applescript`). macOS
  prompts the first time; if you ever denied it, re-enable it here.

System Settings -> Privacy & Security -> Microphone / Accessibility / Automation,
and add (or toggle on) your terminal. **If Jarvis says it's "blocked from
controlling other apps," this is the fix** — closing windows and quitting apps
won't work until Accessibility + Automation are granted. (Screen Recording is
only needed for the Phase 6 vision fallback.)

---

## Run

```bash
source .venv/bin/activate
python main.py
```

A menu-bar icon appears. Jarvis starts **asleep**.

**Wake / sleep session:**

1. Say **"Hey Jarvis"** once. It wakes and greets you.
2. While **awake**, just speak commands back-to-back — no need to say its name again:
   - "open VS Code" / "open Safari" / "pull up WhatsApp" (instant — it matches
     against your actually-installed apps, so mis-hearings still resolve)
   - "open my downloads folder" / "open the desktop" / "open ~/projects"
   - "close this window" / "quit Chrome"
   - "search YouTube for lofi beats and play the first one"
   - "what's the capital of France" (it just answers)
   - "write a Python script that prints the first 10 primes and run it"
   - "set my volume to 30"
   - "delete the file ~/Desktop/old.txt" (asks you to confirm first)
3. Say **"go to sleep"** (or "Jarvis turn off", "stop listening", "goodbye") to end the session, then it waits for the wake word again.

**Controls:**

- **"stop"** (or the tray **Stop** item) interrupts the current action/speech but keeps the session awake.
- The tray **Sleep now** item ends the session manually.

Greetings and extra sleep phrases are configurable under `session:` in `config.yaml`.

> Note: while awake, Jarvis listens continuously. It only transcribes after the wake word, so nothing is sent anywhere while asleep. If room echo of its own voice ever trips it, lower the mic gain or add a sleep phrase.

---

## Always-on (Siri-like) auto-start

To have Jarvis start at login and stay running with no terminal — just say "Hey
Jarvis" — install the macOS LaunchAgent:

```bash
./scripts/install_autostart.sh
```

This:

- installs a LaunchAgent (`~/Library/LaunchAgents/com.isaacforson.jarvis.plist`)
  that launches Jarvis at login and relaunches it if it crashes,
- starts it immediately, and
- builds a clickable `~/Applications/Jarvis.app` you can open any time.

Quit it from the menu-bar **Quit** item (it won't relaunch until next login).
Logs are written to `~/.jarvis/jarvis.out.log` and `jarvis.err.log`. Remove the
whole thing with `./scripts/uninstall_autostart.sh`.

> **Important — don't keep the project in `~/Desktop`, `~/Documents`, or
> `~/Downloads`.** macOS protects those folders, and a background login process
> can't read files inside them (the agent fails with "can't open input file").
> Keep Jarvis somewhere like `~/Jarvis`. Also grant the permissions below, or the
> background process can hear/see nothing.

---

## Test

```bash
source .venv/bin/activate
pytest tests/ -q
```

Router and primitive tests mock the OS layer, so they run without audio hardware or models.

---

## What's intentionally NOT here yet

- **Vision** fallback (screenshot -> locate -> click) for opaque UIs (Phase 6).
- **Learned skills** - promoting a successful improvised sequence to a fast path (Phase 5).
- **Windows** implementation behind `platforms/windows.py` (Phase 7).
- **Packaging** into an installable app + Tauri/Electron shell (Phase 7).
