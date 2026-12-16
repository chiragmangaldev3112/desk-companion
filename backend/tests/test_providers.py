"""Chat providers: message conversion, request shape, streaming, key handling, and the privacy fallback."""

import asyncio
import json
import os

import httpx
import pytest

from companion.ai import llm, providers
from companion.ai.providers import convert, secrets
from companion.ai.providers.anthropic import AnthropicProvider
from companion.ai.providers.bedrock import BedrockProvider
from companion.ai.providers.openai import OpenAICompatible
from companion.security import privacy

HISTORY = [
    {"role": "system", "content": "be brief"},
    {"role": "user", "content": "open notes"},
    {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "open_app", "arguments": {"name": "Notes"}}}]},
    {"role": "tool", "tool_name": "open_app", "content": "opened Notes"},
]
TOOLS = [
    {
        "type": "function",
        "function": {"name": "open_app", "description": "Launch an app", "parameters": {"type": "object", "properties": {}}},
    }
]


def run(gen):
    async def collect():
        return [event async for event in gen]

    return asyncio.run(collect())


@pytest.fixture
def web(monkeypatch):
    """Replace the network: returns a list that records requests, and a setter for the response."""
    seen, reply = [], {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(reply.get("status", 200), content=reply["body"])

    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    return seen, reply


@pytest.fixture(autouse=True)
def keys(monkeypatch, tmp_path):
    monkeypatch.setattr(secrets, "_FILE", tmp_path / "provider.env")
    for name in (
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GEMINI_API_KEY",
        "AZURE_OPENAI_API_KEY",
        "AWS_BEARER_TOKEN_BEDROCK",
        "OPENAI_BASE_URL",
    ):
        monkeypatch.delenv(name, raising=False)


# ---------------------------------------------------------------- conversion
def test_openai_conversion_pairs_tool_results_with_their_calls():
    out = convert.to_openai(HISTORY)
    call = out[2]["tool_calls"][0]
    assert call["function"] == {"name": "open_app", "arguments": '{"name": "Notes"}'}
    assert out[3] == {"role": "tool", "tool_call_id": call["id"], "content": "opened Notes"}
    assert out[2]["content"] is None


def test_anthropic_conversion_puts_system_aside_and_results_in_a_user_turn():
    system, turns = convert.to_anthropic(HISTORY)
    assert system == "be brief"
    assert turns[1]["content"][0]["type"] == "tool_use" and turns[1]["content"][0]["input"] == {"name": "Notes"}
    assert turns[2]["role"] == "user" and turns[2]["content"][0]["tool_use_id"] == turns[1]["content"][0]["id"]


def test_bedrock_conversion_shape():
    system, turns = convert.to_bedrock(HISTORY)
    assert system == [{"text": "be brief"}]
    assert turns[1]["content"][0]["toolUse"]["name"] == "open_app"
    assert turns[2]["content"][0]["toolResult"]["toolUseId"] == turns[1]["content"][0]["toolUse"]["toolUseId"]


# ---------------------------------------------------------------- streaming
def sse(*events, done=True):
    return "".join(f"data: {json.dumps(e)}\n\n" for e in events).encode() + (b"data: [DONE]\n\n" if done else b"")


def test_openai_streams_text_and_joins_tool_call_fragments(web, monkeypatch):
    seen, reply = web
    monkeypatch.setenv("OPENAI_API_KEY", "test-key-123")
    reply["body"] = sse(
        {"choices": [{"delta": {"content": "Hel"}}]},
        {"choices": [{"delta": {"content": "lo"}}]},
        {"choices": [{"delta": {"tool_calls": [{"index": 0, "function": {"name": "open_app", "arguments": '{"na'}}]}}]},
        {"choices": [{"delta": {"tool_calls": [{"index": 0, "function": {"arguments": 'me": "Notes"}'}}]}}]},
    )
    events = run(providers.build("openai", "any-model").stream(HISTORY, TOOLS))
    assert events[:2] == [("text", "Hel"), ("text", "lo")]
    assert events[2] == ("tool_calls", [{"function": {"name": "open_app", "arguments": {"name": "Notes"}}}])
    request = seen[0]
    assert str(request.url) == "https://api.openai.com/v1/chat/completions"
    assert request.headers["authorization"] == "Bearer test-key-123"
    assert json.loads(request.content)["model"] == "any-model"


def test_azure_uses_its_header_and_endpoint(web, monkeypatch):
    seen, reply = web
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://res.openai.azure.com/")
    monkeypatch.setenv("AZURE_OPENAI_API_KEY", "azure-test")
    reply["body"] = sse({"choices": [{"delta": {"content": "ok"}}]})
    run(providers.build("azure", "my-deployment").stream(HISTORY, None))
    assert str(seen[0].url) == "https://res.openai.azure.com/openai/v1/chat/completions"
    assert seen[0].headers["api-key"] == "azure-test" and "authorization" not in seen[0].headers


def test_gemini_uses_google_endpoint(web, monkeypatch):
    seen, reply = web
    monkeypatch.setenv("GEMINI_API_KEY", "g-test")
    reply["body"] = sse({"choices": [{"delta": {"content": "ok"}}]})
    run(providers.build("gemini", "some-gemini").stream(HISTORY, None))
    assert str(seen[0].url).startswith("https://generativelanguage.googleapis.com/v1beta/openai/")


def test_anthropic_request_and_stream(web, monkeypatch):
    seen, reply = web
    monkeypatch.setenv("ANTHROPIC_API_KEY", "a-test")
    reply["body"] = sse(
        {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": "Hi"}},
        {"type": "content_block_start", "index": 1, "content_block": {"type": "tool_use", "name": "open_app"}},
        {"type": "content_block_delta", "index": 1, "delta": {"type": "input_json_delta", "partial_json": '{"name": "Notes"}'}},
        done=False,  # Anthropic does not send OpenAI's [DONE] line
    )
    events = run(AnthropicProvider("some-claude").stream(HISTORY, TOOLS))
    assert events == [("text", "Hi"), ("tool_calls", [{"function": {"name": "open_app", "arguments": {"name": "Notes"}}}])]
    body = json.loads(seen[0].content)
    assert seen[0].headers["x-api-key"] == "a-test" and seen[0].headers["anthropic-version"]
    assert body["system"] == "be brief" and body["tools"][0]["input_schema"] == TOOLS[0]["function"]["parameters"]


def test_bedrock_converse(web, monkeypatch):
    seen, reply = web
    monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", "b-test")
    monkeypatch.setenv("AWS_REGION", "eu-west-1")
    reply["body"] = json.dumps(
        {"output": {"message": {"content": [{"text": "Hi"}, {"toolUse": {"name": "open_app", "input": {"name": "Notes"}}}]}}}
    ).encode()
    events = run(BedrockProvider("vendor.model-v1:0").stream(HISTORY, TOOLS))
    assert events == [("text", "Hi"), ("tool_calls", [{"function": {"name": "open_app", "arguments": {"name": "Notes"}}}])]
    assert seen[0].url.host == "bedrock-runtime.eu-west-1.amazonaws.com"
    assert "vendor.model-v1%3A0/converse" in str(seen[0].url) and seen[0].headers["authorization"] == "Bearer b-test"


def test_provider_errors_do_not_leak_the_key(web, monkeypatch):
    seen, reply = web
    monkeypatch.setenv("OPENAI_API_KEY", "super-secret-test")
    reply.update(status=401, body=b'{"error": "bad key"}')
    with pytest.raises(RuntimeError) as raised:
        run(providers.build("openai", "m").stream(HISTORY, None))
    assert "401" in str(raised.value) and "super-secret-test" not in str(raised.value)


# ---------------------------------------------------------------- keys and choosing
def test_missing_key_says_what_to_set_without_a_value():
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        run(AnthropicProvider("m").stream(HISTORY, None))


def test_environment_beats_the_key_file_and_a_shared_file_is_ignored(monkeypatch, tmp_path):
    keyfile = tmp_path / "provider.env"
    keyfile.write_text("# comment\nOPENAI_API_KEY='from-file'\nGEMINI_API_KEY=g\n")
    if os.name == "posix":
        keyfile.chmod(0o644)
        assert secrets.get("OPENAI_API_KEY") == ""  # readable by others: ignored
        keyfile.chmod(0o600)
    assert secrets.get("OPENAI_API_KEY") == "from-file"
    monkeypatch.setenv("OPENAI_API_KEY", "from-env")
    assert secrets.get("OPENAI_API_KEY") == "from-env"


def test_build_rejects_bad_configuration(monkeypatch):
    with pytest.raises(ValueError, match="unknown"):
        providers.build("nope", "m")
    with pytest.raises(ValueError, match="CHAT_MODEL"):
        providers.build("openai", "")
    with pytest.raises(ValueError, match="AZURE_OPENAI_ENDPOINT"):
        providers.build("azure", "m")
    with pytest.raises(ValueError, match="OPENAI_BASE_URL"):
        providers.build("openai-compatible", "m")
    assert providers.build("claude-code", "").tools is False


def test_any_local_server_counts_as_local(monkeypatch):
    monkeypatch.setenv("OPENAI_BASE_URL", "http://127.0.0.1:1234/v1")
    assert providers.build("openai-compatible", "m").local is True
    monkeypatch.setenv("OPENAI_BASE_URL", "https://example.com/v1")
    assert providers.build("openai-compatible", "m").local is False
    assert OpenAICompatible("x", "m", "http://localhost:8000/v1", "K", key_optional=True).headers() == {}


# ---------------------------------------------------------------- privacy mode
def test_privacy_mode_swaps_a_cloud_provider_for_the_local_model(monkeypatch):
    cloud = AnthropicProvider("some-claude")
    monkeypatch.setattr(llm, "_provider", cloud)
    assert llm.provider() is cloud and llm.leaves_machine() and llm.status()["cloud"] is True
    privacy.set_enabled(True)
    assert llm.provider().name == "ollama" and not llm.leaves_machine()


# ---------------------------------------------------------------- a history every provider accepts
def call(name="open_app"):
    return {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": name, "arguments": {}}}]}


def test_tidy_drops_a_tool_result_whose_call_was_cut_off():
    cut = [
        {"role": "tool", "tool_name": "x", "content": "orphan"},
        {"role": "assistant", "content": "ok"},
        {"role": "user", "content": "hi"},
    ]
    assert [m["role"] for m in convert.tidy(cut)] == ["user"]


def test_tidy_drops_a_tool_call_that_never_got_its_result():
    history = [{"role": "system", "content": "s"}, {"role": "user", "content": "do it"}, call()]  # interrupted while the tool ran
    assert convert.tidy(history) == history[:2]
    kept = convert.tidy([*history, {"role": "tool", "tool_name": "open_app", "content": "done"}])
    assert kept[-1]["role"] == "tool" and kept[-2].get("tool_calls")


def test_tidy_joins_neighbouring_turns_and_leaves_a_valid_exchange_alone():
    history = [{"role": "user", "content": "a"}, {"role": "user", "content": "b"}, call(), {"role": "tool", "content": "r"}]
    out = convert.tidy(history)
    assert out[0] == {"role": "user", "content": "a\nb"} and out[1:] == history[2:]
    _, turns = convert.to_bedrock(out)
    assert [t["role"] for t in turns] == ["user", "assistant", "user"]


def test_the_chat_client_tidies_before_every_provider(monkeypatch):
    seen = []

    class Spy:
        name, model, local, tools = "spy", "m", True, True

        async def stream(self, messages, tools):
            seen.append(messages)
            yield "text", "ok"

    monkeypatch.setattr(llm, "_provider", Spy())
    run(llm.chat_stream([{"role": "tool", "content": "orphan"}, {"role": "user", "content": "hi"}], None))
    assert seen == [[{"role": "user", "content": "hi"}]]


def test_a_server_that_echoes_the_key_cannot_leak_it(web, monkeypatch):
    seen, reply = web
    monkeypatch.setenv("OPENAI_API_KEY", "echoed-key-123456")
    reply.update(status=400, body=b'{"error": "bad request", "headers": {"authorization": "Bearer echoed-key-123456"}}')
    with pytest.raises(RuntimeError) as raised:
        run(providers.build("openai", "m").stream(HISTORY, None))
    assert "echoed-key-123456" not in str(raised.value) and "[hidden]" in str(raised.value)


def test_parallel_tool_calls_without_an_index_stay_separate(web, monkeypatch):
    seen, reply = web
    monkeypatch.setenv("GEMINI_API_KEY", "g-test")

    def part(**fields):
        return {"choices": [{"delta": {"tool_calls": [fields]}}]}

    reply["body"] = sse(
        part(id="a", function={"name": "open_app", "arguments": '{"name": "Notes"}'}),
        part(id="b", function={"name": "open_url", "arguments": '{"url": "x.com"}'}),
    )
    events = run(providers.build("gemini", "m").stream(HISTORY, TOOLS))
    assert [c["function"]["name"] for c in events[0][1]] == ["open_app", "open_url"]
    assert events[0][1][1]["function"]["arguments"] == {"url": "x.com"}
