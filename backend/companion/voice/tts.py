"""Text to speech (Kokoro)."""

import io
import re
import wave

import numpy as np

from companion.config import MODELS_DIR
from companion.voice.text import has_hindi


class TTS:
    def __init__(self):
        self._k = None
        self.model_path = next(
            (MODELS_DIR / n for n in ("kokoro-v1.0.int8.onnx", "kokoro-v1.0.onnx") if (MODELS_DIR / n).exists()), None
        )  # int8 uses ~1/4 the RAM
        self.available = self.model_path is not None and (MODELS_DIR / "voices-v1.0.bin").exists()

    def _load(self):
        if self._k is None:
            # onnxruntime auto-picks CUDA/CoreML/DirectML if the matching build is installed, else CPU.
            import onnxruntime as ort
            from kokoro_onnx import Kokoro

            so = ort.SessionOptions()
            so.intra_op_num_threads = 3
            so.inter_op_num_threads = 1  # cap CPU use: speech needs bursts, not every core
            self._k = Kokoro.from_session(
                ort.InferenceSession(str(self.model_path), sess_options=so, providers=["CPUExecutionProvider"]),
                str(MODELS_DIR / "voices-v1.0.bin"),
            )
        return self._k

    def _with_pronunciations(self, text: str, lang_code: str):
        """If the text contains a word with a pronunciation override, return (phoneme string, True), else (text, False)."""
        try:
            from companion import profile

            prons = profile.load().get("pronunciations") or {}
        except Exception:
            return text, False
        if not prons:
            return text, False
        pat = re.compile(r"\b(" + "|".join(re.escape(w) for w in sorted(prons, key=len, reverse=True)) + r")\b", re.I)
        if not pat.search(text):
            return text, False
        low = {w.lower(): ipa for w, ipa in prons.items()}
        k, out, pos = self._load(), [], 0
        for m in pat.finditer(text):
            if m.start() > pos:
                out.append(k.tokenizer.phonemize(text[pos : m.start()], lang_code).strip())
            out.append(low[m.group(1).lower()])
            pos = m.end()
        if pos < len(text):
            out.append(k.tokenizer.phonemize(text[pos:], lang_code).strip())
        return " ".join(x for x in out if x), True

    def synth_wav(self, text: str, voice: str, lang: str | None = None) -> tuple[bytes, float]:
        """lang: session language ('hi','es',...). Devanagari text always gets the Hindi voice."""
        from companion.config import LANGUAGES

        spec = LANGUAGES.get(lang or "") or (LANGUAGES["hi"] if has_hindi(text) else None)
        if spec and spec["code"]:
            samples, sr = self._load().create(text, voice=spec["voice"], speed=1.0, lang=spec["code"])
        else:
            code = "en-us" if voice[0] == "a" else "en-gb"
            body, is_ph = self._with_pronunciations(text, code)
            samples, sr = self._load().create(body, voice=voice, speed=1.0, lang=code, is_phonemes=is_ph)
        pcm = (np.clip(samples, -1, 1) * 32767).astype(np.int16)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(sr)
            w.writeframes(pcm.tobytes())
        return buf.getvalue(), len(pcm) / sr
