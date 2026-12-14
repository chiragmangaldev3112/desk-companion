"""Speech in and out."""

from companion.voice.stt import STT
from companion.voice.text import clean_for_speech, eager_split, extract_emotion, has_hindi, split_ready
from companion.voice.tts import TTS
from companion.voice.wake import match_wake

__all__ = ["STT", "TTS", "clean_for_speech", "eager_split", "extract_emotion", "has_hindi", "match_wake", "split_ready"]
