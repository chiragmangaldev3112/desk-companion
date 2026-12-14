"""Speech to text (faster-whisper)."""

import gc
import threading
import time

import numpy as np

from companion.config import STT_IDLE_SECONDS, WHISPER_MODEL

_SUPPORTED = {"en", "hi", "es", "fr", "it", "pt", "ja", "zh"}


_MULTI = not WHISPER_MODEL.endswith(".en")


class STT:
    def __init__(self, model: str | None = None, threads: int = 0):
        self.name = model or WHISPER_MODEL
        self.threads = threads
        self._m = None
        self._last = 0.0
        self._lock = threading.Lock()
        threading.Thread(target=self._reaper, daemon=True).start()

    def _reaper(self):
        """Free Whisper's RAM after a quiet period; the next utterance reloads it (a couple of seconds)."""
        while True:
            time.sleep(15)
            with self._lock:
                if self._m is not None and time.time() - self._last > STT_IDLE_SECONDS:
                    self._m = None
                    gc.collect()
                    print("[stt] unloaded after idle", flush=True)

    def transcribe(self, pcm16: bytes, sr: int = 16000, prompt: str | None = None, lang: str | None = None) -> str:
        with self._lock:
            if self._m is None:
                from faster_whisper import WhisperModel

                self._m = WhisperModel(self.name, device="auto", compute_type="int8", cpu_threads=self.threads)
            self._last = time.time()
            model = self._m
        audio = np.frombuffer(pcm16, dtype=np.int16).astype(np.float32) / 32768.0
        segs, info = model.transcribe(
            audio,
            language=lang or (None if (_MULTI and not self.name.endswith(".en")) else "en"),
            vad_filter=True,
            beam_size=1,
            initial_prompt=prompt,
        )
        segs = list(segs)
        self._last = time.time()
        if lang is None and _MULTI and info.language not in _SUPPORTED:  # unsupported language: re-run forced to English
            segs, _ = model.transcribe(audio, language="en", vad_filter=True, beam_size=1, initial_prompt=prompt)
        return " ".join(x.text.strip() for x in segs).strip()
