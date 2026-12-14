# Contributing

## Set up

Follow the [README](README.md), then:

```sh
uv pip install --python backend/.venv/bin/python -r backend/requirements-dev.txt
```

## Before you open a pull request

```sh
backend/.venv/bin/ruff check backend app/scripts
backend/.venv/bin/ruff format --check backend app/scripts
backend/.venv/bin/python -m pytest
cd app && npm test && npm run format:check && npm run build
```

## Conventions

- Names for messages, tools, agent states and approval kinds are enums in `backend/companion/constants.py`. Message,
  tool and agent state names are also in `app/src/shared/constants.js`; change both together.
- Limits and timings are constants, not numbers in the middle of code.
- Fix a bug with a test that fails first.
- Tests must not drive real applications or read your Keychain. `backend/tests/conftest.py` blocks it; do not work around
  it.
- Never commit anything from `data/`, `models/`, `app/assets/` or `demo/`.

## Add a tool

1. Add its name to `ToolName` in both constants files.
2. Declare it in the fitting module under `backend/companion/server/tools/`:

```python
@tool(ToolName.MY_TOOL, "What it does, written for the model.", {"text": STRING}, required=("text",), private="the thing it reads")
async def my_tool(session, args: dict) -> str:
    return "what happened"
```

Set `private` if it reads something personal or sends data off the machine, so privacy mode turns it off. Anything that
sends or changes something on the user's behalf must ask for approval first (`session.request_approval`).

## Add a window message

Add it to `ClientMsg` (window to server) or `ServerMsg` (server to window), then add a handler in
`server/handlers.py` or in the renderer's handler table in `app/src/renderer/app.js`.
