# Choosing a model

By default every reply comes from a model running on your own machine through [Ollama](https://ollama.com). You can
switch to a cloud model with two settings: `CHAT_PROVIDER` and `CHAT_MODEL`.

| `CHAT_PROVIDER` | Models | Key | Notes |
|---|---|---|---|
| `ollama` (default) | Anything you have pulled | none | Local. `CHAT_MODEL` defaults to `qwen3:8b`; the model must support tool calls to use tools |
| `openai` | OpenAI models | `OPENAI_API_KEY` | `CHAT_MODEL` required. Set `OPENAI_BASE_URL` to use another endpoint |
| `anthropic` | Claude models | `ANTHROPIC_API_KEY` | `CHAT_MODEL` defaults to `claude-haiku-5-5` |
| `gemini` | Google Gemini models | `GEMINI_API_KEY` | `CHAT_MODEL` required. Uses Google's OpenAI-compatible endpoint |
| `azure` | Your Azure OpenAI deployments | `AZURE_OPENAI_API_KEY` and `AZURE_OPENAI_ENDPOINT` | `CHAT_MODEL` is the deployment name |
| `bedrock` | Models on Amazon Bedrock | `AWS_BEARER_TOKEN_BEDROCK`, optional `AWS_REGION` (default `us-east-1`) | `CHAT_MODEL` is the model id. Replies arrive whole, not word by word |
| `claude-code` | Claude, through the `claude` command | your own Claude login, no key | Text only: it cannot call tools. Rule-based requests (timers, reminders, messages) still work |
| `openai-compatible` | LM Studio, vLLM, llama.cpp, OpenRouter, Mistral... | `OPENAI_API_KEY` if the server needs one | Needs `OPENAI_BASE_URL`, for example `http://127.0.0.1:1234/v1` |

Model names change often, so only Anthropic has a default. Use the name your provider shows you.

## Keys

Put a key in an environment variable before starting the app, or in `data/provider.env`, one `NAME=value` per line:

```
ANTHROPIC_API_KEY=...
```

On macOS and Linux the file must be readable by you only (`chmod 600 data/provider.env`), or it is ignored. Keys are
never written to logs or error messages and are sent only to their own provider. Do not paste keys into chat or commit
them: `data/` is ignored by git. If an app started at login cannot see your shell's environment, use the file.

## What leaves your machine with a cloud provider

- Everything you say or type to the assistant, and its replies.
- Results of tools it calls (a clipboard read, a calendar lookup, a screen description) and remembered facts it retrieves.

What always stays local: screenshots and the screen-control planner (they use the local vision and chat models), the
message parser, speech recognition, text to speech, memory storage, and the screen-watch note (it is not added to a
cloud provider's prompt). While **privacy mode** is on, a cloud provider is replaced by the local model.

The window shows a ☁ chip when a cloud model is answering. Check your provider's data policy before using it with
anything sensitive.

## Limits

- An address on your own machine counts as local. If a local server forwards to a cloud service, privacy mode cannot
  tell, so do not point `openai-compatible` at a forwarding proxy and treat it as private.
- `claude-code` runs the `claude` command in plan mode in an empty folder, but Claude Code has its own tools, such as
  web access, that this app does not control.
- The cloud providers were written to each API's documentation and are tested with simulated responses, not against the
  live services. Please report problems.
- Tool calling quality depends on the model. Small local models sometimes claim to have done things they did not, so the
  important actions (messages, privacy mode, timers) are handled by rules and confirmation cards, not by the model.
