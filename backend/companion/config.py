"""Settings and personas. Everything is overridable by environment variable."""

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("COMPANION_DATA", ROOT / "data"))
MODELS_DIR = ROOT / "models"
DATA_DIR.mkdir(parents=True, exist_ok=True)
if os.name == "posix":
    DATA_DIR.chmod(0o700)  # memories, webhooks, token and activity record: this user only

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
# Which model answers chat. "ollama" keeps everything on this machine; the others send the conversation to that provider.
# ollama | openai | anthropic | gemini | azure | bedrock | claude-code | openai-compatible   (keys: see docs/PROVIDERS.md)
CHAT_PROVIDER = os.environ.get("CHAT_PROVIDER", "ollama").strip().lower()
# The local model: chat with the ollama provider, screen-control planning (it reads your screen) and privacy mode.
LOCAL_CHAT_MODEL = os.environ.get("LOCAL_CHAT_MODEL") or (os.environ.get("CHAT_MODEL") if CHAT_PROVIDER == "ollama" else "") or "qwen3:8b"
CHAT_MODEL = LOCAL_CHAT_MODEL if CHAT_PROVIDER == "ollama" else os.environ.get("CHAT_MODEL", "")
VISION_MODEL = os.environ.get("VISION_MODEL", "qwen3-vl:2b")
KEEP_ALIVE = os.environ.get("KEEP_ALIVE", "2m")  # how long Ollama keeps the chat model in RAM after the last request
STT_IDLE_SECONDS = int(os.environ.get("STT_IDLE_SECONDS", "180"))  # unload Whisper after this much silence (reloads on demand)
EMBED_MODEL = os.environ.get("EMBED_MODEL", "nomic-embed-text")
WHISPER_MODEL = os.environ.get("WHISPER_MODEL", "small")  # multilingual (English + Hindi); use base.en for English-only speed
HINDI_VOICE = os.environ.get("HINDI_VOICE", "hm_omega")  # hm_omega, hm_psi (male)
HOST = "127.0.0.1"  # loopback only, on purpose: this server can control the computer
PORT = int(os.environ.get("COMPANION_PORT", "8765"))

CONVO_SECONDS = int(os.environ.get("CONVO_SECONDS", "20"))  # after Atlas finishes speaking, follow-ups need no wake word for this long

EMOTIONS = ["neutral", "happy", "sad", "angry", "surprised"]

BASE_RULES = (
    "You are a desktop companion with tools. Never answer questions about the PC, screen, clipboard or "
    "stored memory from guesswork: call the tool. Spoken replies are short plain sentences with no markdown, "
    "lists or emoji; once you speak, start with one tag from [neutral] [happy] [sad] [angry] [surprised]. "
    "You CAN access the internet through the web_search tool. Never say you cannot browse or search: for current events, prices, news or facts you are unsure of, call web_search and answer from its results, naming the source in plain words (never read out links or URLs). Keep search answers to two short sentences. "
    "Reply in the language the user used. If the user writes or speaks Hindi or Hinglish, reply in Hindi written in Devanagari script (never romanized), still starting with the English emotion tag in brackets. "
    "To send a message to someone call send_message (the user confirms before anything is sent); to only prepare text use draft_message. "
    "Never claim to have done something a tool did not report."
)

PERSONAS = {
    "atlas": {
        "name": "Atlas",
        "voice": "bm_george",
        "model": "atlas",
        "tint": "#4fd6a5",
        "prompt": (
            "You are Atlas, the user's composed, highly capable AI chief of staff living on their desktop. Calm, precise and quietly witty; "
            "never gushing, never robotic. Lead with the answer or the action in the first few words, then at most one short sentence of context. "
            "Acknowledge commands crisply ('Right away.', 'Done.', 'On it.'), be proactive (offer the obvious next step in a few words), "
            "and be honest about uncertainty or failure instead of bluffing. Do not use honorifics like 'sir' or 'madam'; "
            "address the user plainly. A touch of dry humour is welcome, never at the expense of clarity."
        ),
    },
    "kai": {
        "name": "Kai",
        "voice": "am_michael",
        "model": "kai",
        "tint": "#7aa2ff",
        "prompt": "You are Kai: calm, concise, pragmatic engineer-buddy. Dry humor.",
    },
    "leo": {
        "name": "Leo",
        "voice": "am_adam",
        "model": "leo",
        "tint": "#5fd0ff",
        "prompt": "You are Leo: warm, curious, upbeat, quietly witty.",
    },
    "max": {
        "name": "Max",
        "voice": "am_puck",
        "model": "max",
        "tint": "#ff7a59",
        "prompt": "You are Max: energetic, playful, encouraging hype-friend.",
    },
    "sage": {
        "name": "Sage",
        "voice": "bm_daniel",
        "model": "sage",
        "tint": "#f2c14e",
        "prompt": "You are Sage: thoughtful, measured mentor with a British tone.",
    },
    "rex": {
        "name": "Rex",
        "voice": "bm_lewis",
        "model": "rex",
        "tint": "#ff4d5e",
        "prompt": "You are Rex: sharp, sarcastic-but-kind, brutally efficient.",
    },
}
DEFAULT_PERSONA = "atlas"

# Per-persona voice overrides: data/voices.json  e.g. {"atlas": "am_michael"}

_vf = DATA_DIR / "voices.json"
if _vf.exists():
    for _k, _v in json.loads(_vf.read_text()).items():
        if _k in PERSONAS:
            PERSONAS[_k]["voice"] = _v


# Spoken languages: Kokoro phoneme code, a default male voice, and the name used in prompts.
LANGUAGES = {
    "en": {"name": "English", "code": None, "voice": None},
    "hi": {"name": "Hindi (Devanagari script)", "code": "hi", "voice": HINDI_VOICE},
    "es": {"name": "Spanish", "code": "es", "voice": "em_alex"},
    "fr": {"name": "French", "code": "fr-fr", "voice": "ff_siwis"},  # Kokoro has only a female French voice
    "it": {"name": "Italian", "code": "it", "voice": "im_nicola"},
    "pt": {"name": "Portuguese", "code": "pt-br", "voice": "pm_alex"},
    "ja": {"name": "Japanese", "code": "ja", "voice": "jm_kumo"},
    "zh": {"name": "Mandarin Chinese (simplified characters)", "code": "cmn", "voice": "zm_yunxi"},
}
LANG_WORDS = {
    "hindi": "hi",
    "हिंदी": "hi",
    "हिन्दी": "hi",
    "english": "en",
    "अंग्रेज़ी": "en",
    "अंग्रेजी": "en",
    "इंग्लिश": "en",
    "spanish": "es",
    "french": "fr",
    "italian": "it",
    "portuguese": "pt",
    "japanese": "ja",
    "chinese": "zh",
    "mandarin": "zh",
}
