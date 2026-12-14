"""Play one line in each male Kokoro voice so you can pick: python voice_samples.py [voice ...]"""

import pathlib
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "backend"))
from companion.voice import TTS

VOICES = sys.argv[1:] or [
    "am_michael",
    "am_fenrir",
    "am_puck",
    "am_echo",
    "am_liam",
    "am_onyx",
    "bm_daniel",
    "bm_fable",
    "bm_george",
    "bm_lewis",
]
t = TTS()
for v in VOICES:
    wav, _ = t.synth_wav("Good evening. I am Atlas. How may I assist you today?", v)
    f = pathlib.Path(tempfile.gettempdir()) / f"voice_{v}.wav"
    f.write_bytes(wav)
    print("playing", v, flush=True)
    subprocess.run(["afplay", str(f)])
