"""Wake-word listener (fully local).

Uses openWakeWord's pretrained `hey_jarvis` model so no audio leaves the device
until the wake word fires. Audio comes from sounddevice in 80 ms / 1280-sample
frames at 16 kHz, which is exactly the chunk size openWakeWord expects.

Heavy deps (openwakeword, sounddevice, numpy) are imported lazily so the rest of
the codebase (and the unit tests) import without audio hardware or models.
"""

from __future__ import annotations

from core.safety import StopEvent


class WakeListener:
    def __init__(self, config: dict) -> None:
        audio = config.get("audio") or {}
        wake = config.get("wake") or {}
        self.sample_rate = int(audio.get("sample_rate", 16000))
        self.blocksize = int(audio.get("blocksize", 1280))
        self.channels = int(audio.get("channels", 1))
        self.model_name = wake.get("model", "hey_jarvis")
        self.threshold = float(wake.get("threshold", 0.5))
        self.framework = wake.get("inference_framework", "onnx")
        self._model = None
        self._score_key: str | None = None

    def _ensure_model(self):
        if self._model is None:
            from openwakeword.model import Model

            self._model = Model(
                wakeword_models=[self.model_name],
                inference_framework=self.framework,
            )
        return self._model

    def _pick_score(self, scores: dict) -> float:
        if self._score_key is None:
            # Prefer the key that mentions our wake word; else the first.
            self._score_key = next(
                (k for k in scores if "jarvis" in k.lower()),
                next(iter(scores), self.model_name),
            )
        return float(scores.get(self._score_key, 0.0))

    def wait_for_wake(self, stop_event: StopEvent) -> bool:
        """Block until the wake word is detected. Returns False if stopped first."""
        import numpy as np
        import sounddevice as sd

        model = self._ensure_model()
        model.reset()

        with sd.InputStream(
            samplerate=self.sample_rate,
            channels=self.channels,
            dtype="int16",
            blocksize=self.blocksize,
        ) as stream:
            while not stop_event:
                data, _ = stream.read(self.blocksize)
                frame = np.frombuffer(bytes(data), dtype=np.int16)
                scores = model.predict(frame)
                if self._pick_score(scores) >= self.threshold:
                    model.reset()
                    return True
        return False
