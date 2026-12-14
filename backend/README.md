# Backend

The Python server: speech, models, tools and security. The app starts it automatically; to run it alone:

```sh
.venv/bin/python server.py        # from this folder, serves 127.0.0.1:8765
```

## Layout

```
server.py              entry point
companion/
  config.py            settings and personas
  constants.py         limits, timings, enums
  interfaces.py        shared types
  profile.py           user name and greeting
  ai/                  Ollama client, chat, vision, memory
  voice/               wake word, speech to text, text to speech
  actions/             apps, reminders, calendar, messaging, screen control
  security/            authentication, privacy mode, activity record
  server/
    app.py             FastAPI application
    handlers.py        one function per window message
    routing/           rule-based handling before the model
    session/           one connected window: replying, speaking, approvals, screen tasks
    tools/             the tool registry and the tools
tests/
```

## Tests

From the repository root:

```sh
backend/.venv/bin/python -m pytest
```

The tests replace the models, microphone, Keychain and application control with fakes.

More in [docs/ARCHITECTURE.md](../docs/ARCHITECTURE.md).
