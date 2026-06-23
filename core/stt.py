"""Streaming speech-to-text with VAD endpointing.

After the wake word fires we capture from the mic in 30 ms frames, use WebRTC
VAD to detect when the user has stopped talking (the "endpoint"), then run the
captured audio through faster-whisper. The Whisper model is loaded once and kept
warm so there is no per-command reload cost.

Heavy deps are imported lazily so unit tests don't need audio or models.
"""

from __future__ import annotations

from core.safety import StopEvent

_FRAME_MS = 30  # WebRTC VAD accepts 10/20/30 ms frames only


class Transcriber:
    def __init__(self, config: dict) -> None:
        audio = config.get("audio") or {}
        stt = config.get("stt") or {}
        self.sample_rate = int(audio.get("sample_rate", 16000))
        self.channels = int(audio.get("channels", 1))
        self.model_id = stt.get("model", "base.en")
        self.compute_type = stt.get("compute_type", "int8")
        self.device = stt.get("device", "cpu")
        self.language = stt.get("language", "en")
        self.endpoint_silence_ms = int(stt.get("endpoint_silence_ms", 800))
        self.max_utterance_s = float(stt.get("max_utterance_s", 15))
        self._model = None
        self._frame_samples = int(self.sample_rate * _FRAME_MS / 1000)

    def _ensure_model(self):
        if self._model is None:
            from faster_whisper import WhisperModel

            self._model = WhisperModel(
                self.model_id, device=self.device, compute_type=self.compute_type
            )
        return self._model

    def warm_up(self) -> None:
        """Load the model ahead of time (call once at startup)."""
        self._ensure_model()

    def listen_until_endpoint(self, stop_event: StopEvent) -> str:
        """Capture one utterance and return its transcript ("" if none)."""
        import numpy as np
        import sounddevice as sd
        import webrtcvad

        vad = webrtcvad.Vad(2)  # 0..3, higher = more aggressive filtering
        collected: list[np.ndarray] = []
        preroll: list[np.ndarray] = []
        triggered = False
        silence_ms = 0
        elapsed_ms = 0
        # If the user never speaks, give up after this long.
        pretrigger_timeout_ms = 5000

        with sd.InputStream(
            samplerate=self.sample_rate,
            channels=self.channels,
            dtype="int16",
            blocksize=self._frame_samples,
        ) as stream:
            while not stop_event:
                data, _ = stream.read(self._frame_samples)
                frame = np.frombuffer(bytes(data), dtype=np.int16)
                if frame.shape[0] != self._frame_samples:
                    continue
                is_speech = vad.is_speech(frame.tobytes(), self.sample_rate)
                elapsed_ms += _FRAME_MS

                if not triggered:
                    preroll.append(frame)
                    if len(preroll) > 8:  # keep ~240 ms of context before speech
                        preroll.pop(0)
                    if is_speech:
                        triggered = True
                        collected.extend(preroll)
                        preroll.clear()
                    elif elapsed_ms >= pretrigger_timeout_ms:
                        return ""
                    continue

                collected.append(frame)
                if is_speech:
                    silence_ms = 0
                else:
                    silence_ms += _FRAME_MS
                    if silence_ms >= self.endpoint_silence_ms:
                        break

                if elapsed_ms >= self.max_utterance_s * 1000:
                    break

        if stop_event or not collected:
            return ""

        import numpy as np  # noqa: F811 (local rebind for clarity)

        audio_i16 = np.concatenate(collected)
        audio_f32 = audio_i16.astype(np.float32) / 32768.0
        model = self._ensure_model()
        segments, _info = model.transcribe(
            audio_f32, language=self.language, beam_size=1, vad_filter=False
        )
        return " ".join(seg.text.strip() for seg in segments).strip()
