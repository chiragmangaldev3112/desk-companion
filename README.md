<h1 align="center">Desk Companion</h1>

<p align="center">
  <b>An open-source AI companion that lives on your desktop.</b><br>
  Talk to it, let it look at your screen and point things out, and choose which model runs it:<br>
  fully local with Ollama, or your own OpenAI, Anthropic, Google, Microsoft or Amazon key.
</p>

<p align="center">
  <a href="https://github.com/chiragmangaldev3112/desk-companion/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/chiragmangaldev3112/desk-companion/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue.svg">
  <img alt="Platforms: macOS, Windows, Linux" src="https://img.shields.io/badge/platforms-macOS%20%7C%20Windows%20%7C%20Linux-lightgrey.svg">
</p>

<p align="center">
  <img src="docs/images/demo.gif" width="300" alt="Switching between the six characters, then approving a message">
  <img src="docs/images/approval.png" width="300" alt="A confirmation card before a Slack message is sent">
</p>

> **Status:** a prototype. It is developed and tested by hand on **macOS**. Windows and Linux are supported in the code, but
> some features are macOS-only for now; see [Platforms](#platforms). Expect rough edges.

## Why

Cloud assistants that control your computer stream your screen to someone else's servers. Desk Companion takes a
different route:

- **You choose where the model runs.** Run everything on your machine, or point it at the provider you already pay for.
- **It asks before it acts.** Nothing is sent without a confirmation card, screen control needs your permission, and a
  privacy mode switches the sensitive parts off.
- **It is a character, not a chat box.** Six robot personas with their own voices, a wake word, and lip-sync.
- **You can read it.** Under 8,000 lines of Python and JavaScript, with tests and docs.

It is not a drop-in replacement for cloud computer-use products such as OpenAI's Skydive. It watches the screen in
snapshots, not live video, and small local models are slower and less accurate. The trade is control and privacy.
It is not affiliated with OpenAI.

## What it can do

| | |
|---|---|
| **Talk** | Wake word ("Hey Atlas"), push-to-talk, follow-ups without repeating the wake word, spoken replies with lip-sync |
| **Languages** | English and Hindi out of the box; Spanish, French, Italian, Portuguese, Japanese and Mandarin on request |
| **Watch the screen** | Opt-in screen watch: every 15 seconds it glances at your screen (only when something changed) so you can ask "what was I just doing?". It skips terminals, password managers and sign-in pages, and stops after 15 minutes |
| **Point things out** | "Where is the Save button?" draws a highlight and a note over the control (macOS) |
| **Control the screen** | Click and type in apps after you allow it |
| **Act on your computer** | Open apps and web pages, arrange windows, read the clipboard, report CPU/RAM/battery, run a focus timer |
| **Messaging** | Draft or send to Slack, Microsoft Teams and Google Chat, always behind a confirmation card |
| **Personal** | Apple Reminders and Calendar, spoken meeting alerts (macOS), encrypted long-term memory |
| **Any model** | Ollama (any model), OpenAI and compatible servers, Anthropic, Google Gemini, Azure OpenAI, Amazon Bedrock, Claude Code. See [docs/PROVIDERS.md](docs/PROVIDERS.md) |
| **Web** | Search the web when asked about current facts |

![The six characters: Atlas, Kai, Leo, Max, Sage and Rex](docs/images/characters.png)

The demo shows the real app and voices with short scripted sample replies.

## Platforms

| | macOS | Windows | Linux |
|---|---|---|---|
| Chat, voice, wake word, memory, personas, privacy mode, all model providers | ✅ | ✅ | ✅ |
| Open apps and web pages, clipboard, system stats, timers, web search | ✅ | ✅ | ✅ |
| Slack (token), Teams and Google Chat (webhooks) | ✅ | ✅ | ✅ |
| Click and type for you | ✅ | ✅ (pixel-based) | ✅ X11 only (pixel-based) |
| Screen watch | ✅ | ✅ | X11 only |
| Point at a named control | ✅ | ➖ not yet | ➖ not yet |
| Reminders, Calendar, meeting alerts | ✅ | ➖ | ➖ |
| Slack and Teams without a token (drives the app) | ✅ | ➖ | ➖ |
| Start at login | ✅ script | manual | manual |

On Windows and Linux the app has not been run by hand yet; the Python test suite runs there in CI, but it cannot cover
clicking and typing. Please open an issue if something breaks. Linux notes: a compositor is needed for the transparent window, the clipboard needs
`xclip` or `xsel`, and screen features need X11 with `xdotool` (Wayland is not supported). Where the front app cannot
be identified, screen control stays off, because the block list for terminals and password managers would not work.

## Requirements

- macOS, Windows 10+ or a Linux desktop
- [Ollama](https://ollama.com) for local models (optional if you only use a cloud provider)
- Python 3.12 and [uv](https://docs.astral.sh/uv/)
- Node.js 22.12 or newer
- For fully local use: about 10 GB of free disk for the models, and 16 GB of RAM or more

## Setup

```sh
# 1. Python backend           (Windows: .venv\Scripts\python.exe instead of .venv/bin/python)
cd backend
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt

# 2. Local models, if you use Ollama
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

Speech-recognition models are downloaded automatically the first time they are used. macOS asks for Microphone,
Accessibility, Screen Recording, Reminders and Calendar permissions when a feature first needs them; grant only the ones
for features you use.

### Choose a model

Local is the default. To use a cloud model instead, set the provider, the model name and your key, then start the app:

```sh
export CHAT_PROVIDER=anthropic          # openai | anthropic | gemini | azure | bedrock | claude-code | openai-compatible
export CHAT_MODEL=<model name>          # anthropic defaults to claude-haiku-5-5; the others need a name
```

Put the key in an environment variable or in `data/provider.env` (owner-only), never in code or chat. Cloud providers
receive your conversation, so read [docs/PROVIDERS.md](docs/PROVIDERS.md) first. Screenshots and screen-control planning
always stay on local models, and privacy mode switches back to the local model.

### Optional: Live2D avatar

Without this step every persona uses the built-in robot avatar. Live2D's runtime and sample models have their own
licences, so you download them yourself. Read the [Cubism SDK licence](https://www.live2d.com/en/sdk/license/) and the
[Free Material License](https://www.live2d.com/eula/live2d-free-material-license-agreement_en.html) first.

```sh
cd app
npm run fetch-live2d
node scripts/fetch-sample-model.js atlas Natori
```

If you publish screenshots or videos that show a sample model, follow the licence's credit rules. To use your own model,
put it at `app/assets/live2d/<persona>/*.model3.json` (personas: `atlas`, `kai`, `leo`, `max`, `sage`, `rex`).

## Using it

- Say **"Hey Atlas"** (or another persona's name, which switches to them), or type in the box.
- **Cmd/Ctrl+Shift+Space** toggles the microphone, **Esc** interrupts speech, **Cmd/Ctrl+Shift+X** stops screen control.
- After a wake word, follow-ups need no wake word for 20 seconds. Say "that's all" or "bye" to end early.
- "Watch my screen" / "stop watching" (or the 🔭 button) turns screen watch on and off.
- "Where is the Share button?" points at it. "Speak in Hindi" changes the language.
- Scroll over the character to resize it, double-click to reset, drag to move it.
- Say **"shut down"** to stop everything, including the models and Ollama. The ✕ button closes only the window.

### Messaging

Nothing is sent until you click **Send** on the confirmation card (or say "yes, send it"). The card shows the exact
recipient and text.

| Service | How to set it up |
|---|---|
| Slack | Set `SLACK_TOKEN` (scopes `chat:write`, `im:write`, `users:read`, `users:read.email`), or on macOS run `app/scripts/set-slack-token.sh` yourself to keep it in your Keychain. On macOS without a token, the companion opens the conversation in the Slack app and pastes the message for you to send. |
| Google Chat | Add an incoming-webhook URL per space in `data/messaging.json`: `{"gchat": {"spaces": {"eng team": "<webhook URL>"}}}` |
| Microsoft Teams | Add a channel webhook the same way under `"teams": {"channels": {…}}`. On macOS, direct messages open in the Teams app. |

Webhook URLs and tokens are secrets. Keep them out of chat and out of git; `data/` is ignored by git. Sending to real
Slack, Teams and Google Chat workspaces has had little testing, so check the first messages yourself.

### Screen control

Ask for something like "click 8 on the Calculator". On macOS the app reads the window's real controls through
Accessibility and a local model chooses the next step; elsewhere it works from a screenshot, which is less accurate. You
allow it per task or until you switch it off, a red ring shows each target, and ⏹ stops it.

It refuses terminals, password managers, system settings and apps that can run commands, and it does not type into
windows whose title looks like a sign-in or payment page. Treat it as experimental and watch what it does.

### Start at login

On macOS, `app/scripts/install-autostart.sh` installs a per-user LaunchAgent and `uninstall-autostart.sh` removes it. On
Windows and Linux, add `npm start` (run in the `app` folder) to your startup apps. Set your name for the greeting in
`data/profile.json`:

```json
{ "name": "Sam", "greet": true }
```

## Privacy mode

Click 🔒 or type "privacy mode on". While it is on, the microphone, screen capture, watch and control, clipboard, web
access, messaging, calendar, reminders and Claude tasks are off, a cloud model is replaced by the local one, and the
current chat history and pending approvals are dropped. The setting survives restarts, and `COMPANION_PRIVACY=1` forces
it on.

This lowers risk. It does **not** make the app HIPAA or PHI compliant. See [SECURITY.md](SECURITY.md) for what is and is
not protected.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `CHAT_PROVIDER` | `ollama` | Which provider answers chat; see [docs/PROVIDERS.md](docs/PROVIDERS.md) |
| `CHAT_MODEL` | `qwen3:8b` for Ollama | Chat model; it should support tool calls |
| `LOCAL_CHAT_MODEL` | `qwen3:8b` | Local model for screen control, message parsing and privacy mode |
| `VISION_MODEL` | `qwen3-vl:2b` | Local model that describes the screen |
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
docs/       Architecture and model providers                             → docs/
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

This project is not affiliated with or endorsed by OpenAI, Live2D, Anthropic, Slack, Microsoft, Google, Amazon or Apple.
