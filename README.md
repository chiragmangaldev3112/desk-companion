# Desk Companion

A local-first AI companion that lives on your desktop: an animated character in a transparent, always-on-top window that
you talk to, and that can act on your Mac.

The language, speech and vision models run on your own machine (Ollama, faster-whisper, Kokoro). No cloud AI account is
needed.

> **Status:** a personal prototype, built and tested on **macOS**. Windows and Linux are not supported yet: app control,
> reminders, calendar and screen control use macOS APIs.

## What it can do

| | |
|---|---|
| **Talk** | Wake word ("Hey Atlas"), push-to-talk, follow-ups without repeating the wake word, spoken replies with lip-sync |
| **Languages** | English and Hindi out of the box; Spanish, French, Italian, Portuguese, Japanese and Mandarin on request |
| **Act on your Mac** | Open apps and web pages, arrange windows, read the clipboard, report CPU/RAM/battery, run a focus timer |
| **See and control the screen** | Describe what is on screen; click and type in apps after you allow it |
| **Messaging** | Draft or send to Slack, Microsoft Teams and Google Chat, always behind a confirmation card |
| **Personal** | Apple Reminders, Apple Calendar, spoken meeting alerts, encrypted long-term memory |
| **Web** | Search the web when asked about current facts |
| **Characters** | Six switchable personas, each with its own voice, personality and avatar |

Some things leave your machine by nature: web search, opening web pages, sending messages, and the optional "ask Claude"
tool. [Privacy mode](#privacy-mode) turns all of them off.

## Requirements

- macOS (developed on Apple silicon)
- [Ollama](https://ollama.com)
- Python 3.12 and [uv](https://docs.astral.sh/uv/)
- Node.js 22.12 or newer
- About 10 GB of free disk for the models. 16 GB of RAM or more is recommended.

## Setup

```sh
# 1. Python backend
cd backend
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt

# 2. Language, vision and embedding models
ollama pull qwen3:8b
ollama pull qwen3-vl:2b
ollama pull nomic-embed-text

# 3. Voice: put these two files in a models/ folder at the repository root
#    kokoro-v1.0.int8.onnx and voices-v1.0.bin, from the "model-files-v1.0" release of
#    https://github.com/thewh1teagle/kokoro-onnx

# 4. App
cd ../app
npm install
npm start          # starts the Python backend for you
```

Speech-recognition models are downloaded automatically the first time they are used.

macOS asks for Microphone, Accessibility, Screen Recording, Reminders and Calendar permissions when a feature first needs
them. Grant only the ones for features you use.

### Optional: Live2D avatar

Without this step every persona uses the built-in robot avatar. Live2D's runtime and sample models have their own
licences, so they are downloaded by you and are not part of this repository. Read the
[Cubism SDK licence](https://www.live2d.com/en/sdk/license/) and the
[Free Material License](https://www.live2d.com/eula/live2d-free-material-license-agreement_en.html) first.

```sh
cd app
npm run fetch-live2d
node scripts/fetch-sample-model.js atlas Natori
```

If you publish screenshots or videos that show a sample model, follow the licence's credit rules.

To use your own model, put it at `app/assets/live2d/<persona>/*.model3.json` (personas: `atlas`, `kai`, `leo`, `max`,
`sage`, `rex`).

## Using it

- Say **"Hey Atlas"** (or another persona's name, which switches to them), or type in the box.
- **Cmd+Shift+Space** toggles the microphone, **Esc** interrupts speech, **Cmd+Shift+X** stops screen control.
- After a wake word, follow-ups need no wake word for 20 seconds. Say "that's all" or "bye" to end early.
- "Speak in Hindi" / "switch back to English" changes the language.
- Scroll over the character to resize it, double-click to reset, drag to move it.
- Say **"shut down"** to stop everything, including the models and Ollama. The ✕ button closes only the window.

### Messaging

Nothing is sent until you click **Send** on the confirmation card (or say "yes, send it"). The card shows the exact
recipient and text.

| Service | How to set it up |
|---|---|
| Slack | Run `app/scripts/set-slack-token.sh` yourself in Terminal to keep a token in your Keychain (scopes `chat:write`, `im:write`, `users:read`, `users:read.email`). Without a token, the companion opens the conversation in the Slack app and pastes the message for you to send. |
| Google Chat | Add an incoming-webhook URL per space in `data/messaging.json`: `{"gchat": {"spaces": {"eng team": "<webhook URL>"}}}` |
| Microsoft Teams | Add a channel webhook the same way under `"teams": {"channels": {…}}`. Direct messages open in the Teams app. |

Webhook URLs and tokens are secrets. Keep them out of chat and out of git; `data/` is ignored by git.

Sending to real Slack, Teams and Google Chat workspaces has had little testing. Check the first messages yourself.

### Screen control

Ask for something like "click 8 on the Calculator". The app reads the window's real controls through macOS Accessibility
and a local model chooses the next step. You allow it per task or until you switch it off, a red ring shows each target,
and ⏹ stops it. Where an app exposes no controls it falls back to a small vision model, which is much less accurate.

It refuses terminals, password managers, System Settings and apps that can run commands, and it does not type on
windows whose title looks like a sign-in or payment page. Treat it as experimental and watch what it does.

### Start at login

`app/scripts/install-autostart.sh` installs a per-user LaunchAgent; `uninstall-autostart.sh` removes it. The companion
greets you when you log in or wake the laptop. Set your name in `data/profile.json`:

```json
{ "name": "Sam", "greet": true }
```

## Privacy mode

Click 🔒 or type "privacy mode on". While it is on, the microphone, screen capture and control, clipboard, web access,
messaging, calendar, reminders and Claude tasks are off, and the current chat history and pending approvals are dropped.
Typed chat with the local model, opening apps, timers and memory still work. The setting survives restarts, and
`COMPANION_PRIVACY=1` forces it on.

This lowers risk. It does **not** make the app HIPAA or PHI compliant. See [SECURITY.md](SECURITY.md) for what is and is
not protected.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `CHAT_MODEL` | `qwen3:8b` | Ollama chat model; it must support tool calls |
| `VISION_MODEL` | `qwen3-vl:2b` | Model used to describe the screen |
| `EMBED_MODEL` | `nomic-embed-text` | Model used to search memory |
| `WHISPER_MODEL` | `small` | Speech recognition; `base.en` is faster and English only |
| `KEEP_ALIVE` | `2m` | How long Ollama keeps the chat model loaded |
| `STT_IDLE_SECONDS` | `180` | Unload speech recognition after this much silence |
| `CONVO_SECONDS` | `20` | Follow-up window after a reply |
| `GREET_GAP_MINUTES` | `120` | Minimum time between greetings |
| `COMPANION_PORT` | `8765` | Local server port |
| `COMPANION_DATA` | `./data` | Where local user data is kept |
| `OLLAMA_URL` | `http://127.0.0.1:11434` | Where Ollama is listening |
| `HINDI_VOICE` | `hm_omega` | Hindi voice (`hm_omega` or `hm_psi`) |
| `CLAUDE_TIMEOUT` | `240` | Seconds to wait for the "ask Claude" tool |

## Project layout

```
app/        Electron overlay: the window, avatar, microphone and audio    → app/README.md
backend/    Python server: models, tools, security                       → backend/README.md
docs/       How the parts fit together                                   → docs/ARCHITECTURE.md
```

## Development

```sh
uv pip install --python backend/.venv/bin/python -r backend/requirements-dev.txt
backend/.venv/bin/ruff check backend app/scripts
backend/.venv/bin/python -m pytest
cd app && npm test && npm run format:check && npm run build
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Credits and licence

The code is [MIT licensed](LICENSE). The models and libraries it uses keep their own licences, including
[Ollama](https://github.com/ollama/ollama), [Qwen](https://github.com/QwenLM/Qwen3),
[Kokoro](https://huggingface.co/hexgrad/Kokoro-82M), [faster-whisper](https://github.com/SYSTRAN/faster-whisper),
[PixiJS](https://pixijs.com), [pixi-live2d-display](https://github.com/guansss/pixi-live2d-display),
[Electron](https://www.electronjs.org) and Live2D Cubism. Check each before redistributing.

This project is not affiliated with or endorsed by Live2D,
Anthropic, Slack, Microsoft, Google or Apple.
