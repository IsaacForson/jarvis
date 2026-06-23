"""Streaming text-to-speech.

Primary engine is Piper (fast local neural TTS), speaking sentence-by-sentence
so the first words come out almost immediately, and polling the StopEvent
between every audio chunk so the "stop" kill switch can cut playback.

If the Piper voice model isn't installed (or fails to load), it falls back to
the built-in macOS `say` command so Jarvis still talks out of the box with no
downloads. Set a Piper voice in config.yaml for nicer audio.

Piper's Python API has shifted across releases, so synthesis is written to work
with both the older `synthesize_stream_raw` generator and the newer
`synthesize` AudioChunk API.
"""

from __future__ import annotations

import os
import re

from core.safety import StopEvent

_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+")


class Speaker:
    def __init__(self, config: dict) -> None:
        tts = config.get("tts") or {}
        self.voice_model = tts.get("voice_model", "voices/en_US-amy-medium.onnx")
        self.length_scale = float(tts.get("length_scale", 1.0))
        self._voice = None
        self._sample_rate = 22050
        self._use_say = False  # set True when the Piper voice is unavailable

    def _ensure_voice(self):
        """Load Piper if its model exists; otherwise flag the macOS `say` fallback."""
        if self._use_say:
            return None
        if self._voice is not None:
            return self._voice
        if not os.path.exists(self.voice_model):
            print(
                f"[tts] Piper voice not found at {self.voice_model!r}; "
                "using macOS 'say' fallback. See README to install a Piper voice."
            )
            self._use_say = True
            return None
        try:
            from piper import PiperVoice

            self._voice = PiperVoice.load(self.voice_model)
            cfg = getattr(self._voice, "config", None)
            self._sample_rate = int(getattr(cfg, "sample_rate", self._sample_rate))
            return self._voice
        except Exception as exc:  # noqa: BLE001 - degrade gracefully to `say`
            print(f"[tts] Piper failed to load ({exc}); using macOS 'say' fallback.")
            self._use_say = True
            return None

    def warm_up(self) -> None:
        self._ensure_voice()

    @staticmethod
    def _sentences(text: str) -> list[str]:
        text = text.strip()
        if not text:
            return []
        return [s for s in _SENTENCE_RE.split(text) if s.strip()]

    def _iter_pcm(self, voice, sentence: str):
        """Yield int16 PCM bytes for a sentence across Piper API versions."""
        if hasattr(voice, "synthesize_stream_raw"):
            try:
                yield from voice.synthesize_stream_raw(sentence, length_scale=self.length_scale)
            except TypeError:
                yield from voice.synthesize_stream_raw(sentence)
            return
        # Newer API: synthesize() yields AudioChunk objects.
        for chunk in voice.synthesize(sentence):
            data = getattr(chunk, "audio_int16_bytes", None)
            if data is None:
                import numpy as np

                arr = getattr(chunk, "audio_float_array", None)
                if arr is None:
                    continue
                data = (arr * 32767).astype(np.int16).tobytes()
            sr = getattr(chunk, "sample_rate", None)
            if sr:
                self._sample_rate = int(sr)
            yield data

    def speak(self, text: str, stop_event: StopEvent) -> None:
        sentences = self._sentences(text)
        if not sentences:
            return

        voice = self._ensure_voice()
        if voice is None:
            self._speak_macos(text, stop_event)
            return

        import numpy as np
        import sounddevice as sd

        with sd.OutputStream(
            samplerate=self._sample_rate, channels=1, dtype="int16"
        ) as out:
            for sentence in sentences:
                if stop_event:
                    break
                for pcm in self._iter_pcm(voice, sentence):
                    if stop_event:
                        out.abort()
                        return
                    if not pcm:
                        continue
                    out.write(np.frombuffer(pcm, dtype=np.int16))

    def _speak_macos(self, text: str, stop_event: StopEvent) -> None:
        """Fallback voice using the built-in macOS `say` command (interruptible)."""
        import shutil
        import subprocess
        import time

        if shutil.which("say") is None:
            print(f"[tts] (no voice available) {text}")
            return

        # WPM derived loosely from length_scale (1.0 -> ~180 wpm).
        rate = max(100, int(180 / max(self.length_scale, 0.1)))
        proc = subprocess.Popen(["say", "-r", str(rate), text])
        try:
            while proc.poll() is None:
                if stop_event:
                    proc.terminate()
                    break
                time.sleep(0.05)
        finally:
            if proc.poll() is None:
                proc.terminate()
