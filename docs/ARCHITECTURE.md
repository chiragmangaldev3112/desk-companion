# Architecture

## The parts

```
┌──────────────────────────┐   WebSocket 127.0.0.1:8765   ┌──────────────────────────────┐
│ Electron app (app/)      │ ◀──────────────────────────▶ │ Python server (backend/)     │
│ window, avatar, mic,     │   JSON messages + token      │ sessions, routing, tools,    │
│ speakers, approval cards │                              │ security                     │
└──────────────────────────┘                              └───────────────┬──────────────┘
                                                                          │
                                          ┌───────────────┬───────────────┼──────────────┐
                                          ▼               ▼               ▼              ▼
                                       Ollama      faster-whisper      Kokoro        macOS APIs
                                  (chat, vision,      (speech           (voice)   (AppleScript,
                                    embeddings)       to text)                    Accessibility)
```

The Electron main process starts Ollama (if needed) and the Python server, then opens the window. The window only draws,
records and plays audio. All decisions are made in the server.

## One request, start to finish

1. The window sends `chat` (typed), `audio` (push-to-talk) or `wake_audio` (always-on clip).
2. `server/handlers.py` picks the function for that message type from its `HANDLERS` table. Microphone messages are
   dropped while privacy mode is on.
3. For always-on audio, a small Whisper model checks for a wake word first. Only clips addressed to a persona are
   transcribed by the larger model.
4. Requests that must be reliable are handled with plain rules before any model sees them: the privacy switch, shutdown
   and yes/no answers in `server/session/session.py`; language, "remember", web search, messages, reminders, calendar and
   screen requests in `server/routing/`. Small local models sometimes claim to have done things they did not do.
5. Everything else goes to `server/session/replying.py`, which streams from the chat model. The model can call tools
   for up to `MAX_TOOL_ROUNDS` rounds.
6. Text is split into sentences; each is synthesised and sent to the window as soon as it is ready, so speech starts
   before the reply is finished.

## Backend layout

| Package | Responsibility |
|---|---|
| `companion/ai` | Chat providers (`providers/`), the Ollama client, vision and encrypted memory |
| `companion/voice` | Wake word matching, speech to text, text to speech |
| `companion/actions` | Things done on the computer: apps, reminders, calendar, messaging, screen control |
| `companion/security` | Local-server authentication, privacy mode, activity record |
| `companion/server` | FastAPI app, message handlers, routing, sessions and tools |

`constants.py` holds limits, timings and the enums for message names, tool names, agent states and approval kinds.
`interfaces.py` holds the types the server relies on, such as `Transport` (anything that can `send_text`, which is how
tests run a session without a socket).

### Sessions

A `Session` is one connected window. It is composed from small classes that share the state and method signatures
declared in `server/base.py` (`SessionBase`):

| Class | Does |
|---|---|
| `RoutesMixin` | Rule-based handling before the model |
| `ReplyMixin` | The model and tool loop |
| `SpeakingMixin` | Sentence queue and speech |
| `ApprovalsMixin` | Cards that wait for yes or no |
| `ScreenTaskMixin` | The click-and-type loop |
| `WatchMixin` | Opt-in screen watch: periodic glance, kept as a short note |
| `ToolsMixin` | Running a tool, with the privacy gate and activity record |

### Chat providers

`ai/providers/` holds one class per provider behind the `ChatProvider` interface (`stream(messages, tools)`), plus the
conversions from the app's message format to each provider's. `ai/llm.py` picks the configured one and swaps a cloud
provider for local Ollama while privacy mode is on. See [PROVIDERS.md](PROVIDERS.md).

### Tools

Each tool is declared once with the `@tool` decorator in `server/tools/`. The declaration holds the name, the
description and parameters shown to the model, whether privacy mode blocks it, and the function that runs it. The list
sent to the model is generated from that registry, so the two cannot drift apart.

## App layout

| Folder | Responsibility |
|---|---|
| `src/main` | Electron main process: windows, IPC, starting the backend |
| `src/renderer` | The overlay page: connection, audio, avatar, UI panels |
| `src/shared` | Message and state names used by the renderer |

`src/shared/constants.js` mirrors names from `backend/companion/constants.py`. A test in `app/test/` fails if the window
message names or tool names differ; agent states are not checked by it.

## Safety boundaries

| Boundary | Where it is enforced |
|---|---|
| Who may connect | `security/auth.py`: secret token, no web-page origin, loopback host |
| Privacy mode | Inside each sensitive function (`privacy.guarded`), plus the tool registry |
| Sending a message | `server/session/approvals.py`: nothing is sent without an approval |
| Screen control | `actions/screen/policy.py`: blocked apps and sensitive pages |

Details and limits are in [SECURITY.md](../SECURITY.md).
