"""Jarvis tray app + always-on event loop with a wake/sleep session.

The voice loop runs on a daemon thread; rumps owns the main thread for the
menu-bar UI.

Two states:
  ASLEEP  - only the local wake word is running; nothing is transcribed until
            you say "Hey Jarvis", which wakes it for a session.
  AWAKE   - Jarvis listens for back-to-back commands with NO wake word between
            them, until you say a sleep phrase ("go to sleep", "jarvis turn
            off", "stop listening", ...) which returns it to ASLEEP.

The spoken word "stop" (and the tray "Stop" item) only interrupts the current
action/speech; it does NOT end the session.

    [asleep] wake() --> [awake] loop( stt -> route -> execute -> speak ) --> sleep phrase --> [asleep]
"""

from __future__ import annotations

import fcntl
import sys
import threading
import traceback
from pathlib import Path

import rumps
import yaml

from core import brain, orchestrator, safety
from core.agent import Agent
from core.context import Context
from core.memory import Memory
from core.safety import StopEvent
from core.stt import Transcriber
from core.tts import Speaker
from core.wake import WakeListener
from platforms import get_platform

_YES_WORDS = {"yes", "yeah", "yep", "sure", "do it", "confirm", "go ahead", "okay", "ok", "please do"}

CONFIG_PATH = Path(__file__).parent / "config.yaml"


def load_config() -> dict:
    with open(CONFIG_PATH, "r") as fh:
        return yaml.safe_load(fh) or {}


class JarvisApp(rumps.App):
    def __init__(self) -> None:
        super().__init__("Jarvis", title="J", quit_button="Quit")
        self.config = load_config()
        self.stop_event = StopEvent()
        self.shutdown = threading.Event()

        session = self.config.get("session") or {}
        self.greeting_startup = session.get("greeting_startup", "Hey, I'm up if you need me.")
        self.greeting_awake = session.get("greeting_awake", "Hey, what's up?")
        self.greeting_sleep = session.get("greeting_sleep", "Cool, catch you later.")
        self._extra_sleep = {
            safety._normalize_phrase(p) for p in (session.get("extra_sleep_phrases") or [])
        }
        self.awake = False

        self.status_item = rumps.MenuItem("Status: starting...")
        self.menu = [
            self.status_item,
            rumps.MenuItem("Stop", callback=self.on_stop),
            rumps.MenuItem("Sleep now", callback=self.on_sleep),
        ]

        self.platform = get_platform()
        self.transcriber = Transcriber(self.config)
        self.speaker = Speaker(self.config)
        self.wake = WakeListener(self.config)

        brain_cfg = self.config.get("brain") or {}
        self.ctx = Context(platform=self.platform, config=self.config)
        mem_path = brain_cfg.get("memory_path") if brain_cfg.get("persist_memory", True) else None
        self.memory = Memory(int(brain_cfg.get("memory_turns", 12)), path=mem_path)
        self.agent = Agent(
            self.ctx,
            confirmer=self._spoken_confirm,
            stop_event=self.stop_event,
            max_steps=int((self.config.get("brain") or {}).get("max_steps", 6)),
            memory=self.memory,
        )

        self._worker = threading.Thread(target=self._run_loop, daemon=True)
        self._worker.start()

    # -- tray callbacks --------------------------------------------------

    def on_stop(self, _sender) -> None:
        # Interrupt the current action/speech only; keep the session alive.
        self.stop_event.trip()

    def on_sleep(self, _sender) -> None:
        # Manually end the session from the tray.
        self.awake = False
        self.stop_event.trip()

    def _is_sleep(self, transcript: str) -> bool:
        return (
            safety.is_sleep_phrase(transcript)
            or safety._normalize_phrase(transcript) in self._extra_sleep
        )

    def _set_status(self, text: str) -> None:
        self.status_item.title = f"Status: {text}"

    def _say(self, text: str) -> None:
        if not text:
            return
        try:
            self.speaker.speak(text, self.stop_event)
        except Exception:
            traceback.print_exc()

    def _spoken_confirm(self, prompt: str) -> bool:
        """Ask the user out loud and listen for a yes. Used by the safety gate."""
        self._set_status("awaiting confirmation")
        # Keep it casual rather than a formal "Confirm: ...".
        self._say("Heads up - that one's a bit destructive. Want me to go ahead?")
        answer = self.transcriber.listen_until_endpoint(self.stop_event)
        return safety._normalize_phrase(answer or "") in _YES_WORDS

    # -- the loop --------------------------------------------------------

    def _run_loop(self) -> None:
        try:
            self._set_status("warming up models...")
            self.transcriber.warm_up()
            if (self.config.get("brain") or {}).get("use_ollama"):
                self.agent.warm_up()  # preload the LLM so the first command is fast
            self._say(self.greeting_startup)
        except Exception:
            traceback.print_exc()
            self._set_status("startup error - see terminal")

        while not self.shutdown.is_set():
            try:
                if self.awake:
                    self._awake_tick()
                else:
                    self._asleep_tick()
            except Exception:
                traceback.print_exc()
                self._set_status("error - see terminal")
            finally:
                # Re-arm the kill switch so the next turn starts clean.
                self.stop_event.clear()

    def _asleep_tick(self) -> None:
        """Run only the wake word until it fires, then start a session."""
        self._set_status('asleep - say "Hey Jarvis"')
        if not self.wake.wait_for_wake(self.stop_event):
            return  # stopped before waking
        self.awake = True
        self._set_status("awake")
        self._say(self.greeting_awake)

    def _awake_tick(self) -> None:
        """One command turn within an active session (no wake word needed)."""
        self._set_status("awake - listening...")
        transcript = self.transcriber.listen_until_endpoint(self.stop_event)

        # "Stop" or empty/silence: stay awake, just loop and keep listening.
        if self.stop_event or not transcript:
            return
        if safety.is_stop_phrase(transcript):
            return

        # Sleep phrase ends the session. Memory persists across sleep/restart,
        # so it is NOT cleared here (say "forget everything" to wipe it).
        if self._is_sleep(transcript):
            self.awake = False
            self._set_status("going to sleep")
            self._say(self.greeting_sleep)
            return

        # Explicit wipe of remembered context.
        if safety._normalize_phrase(transcript) in {"forget everything", "forget", "wipe your memory", "clear your memory"}:
            self.memory.clear()
            self._say("Forgotten.")
            return

        self._set_status(f"heard: {transcript}")

        # Tier 1: instant deterministic command (no model round-trip).
        fast = brain.route_fast(transcript, self.config)
        if fast is not None:
            result = orchestrator.execute(fast, self.ctx, self._spoken_confirm)
            reply = brain.narrate(result)
            # Record so the agent has context for follow-ups ("now type ...").
            self.memory.add_turn(transcript, reply)
            self._set_status("speaking...")
            self._say(reply)
            return

        # Tier 2: the agent loop composes primitives to do the rest (records itself).
        if (self.config.get("brain") or {}).get("use_ollama"):
            self._set_status("thinking...")
            reply = self.agent.handle(transcript)
            self._set_status("speaking...")
            self._say(reply)
        else:
            self._say("I can't do that one yet. Right now I can open apps, open websites, and type.")


def _acquire_single_instance_lock():
    """Ensure only one Jarvis runs at a time.

    The login auto-start and the clickable app could both try to launch Jarvis;
    whichever starts second grabs no lock and exits quietly, so you never get two
    copies fighting over the mic. The returned handle is kept for the process
    lifetime (closing it releases the lock).
    """
    lock_dir = Path.home() / ".jarvis"
    lock_dir.mkdir(parents=True, exist_ok=True)
    handle = open(lock_dir / "jarvis.lock", "w")
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("Jarvis is already running; exiting this duplicate.")
        sys.exit(0)
    return handle


if __name__ == "__main__":
    _lock = _acquire_single_instance_lock()
    JarvisApp().run()
