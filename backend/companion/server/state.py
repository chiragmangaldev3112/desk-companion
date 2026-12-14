"""Objects shared by every Session. Models load lazily, so importing this is cheap."""

from companion.actions import system as tools
from companion.ai.memory import Memory
from companion.voice import STT, TTS

memory, stt, tts, pomo = Memory(), STT(threads=4), TTS(), tools.Pomodoro()
gate = STT("tiny", threads=2)  # cheap first pass: is this clip even addressed to us?
SESSIONS: set = set()
