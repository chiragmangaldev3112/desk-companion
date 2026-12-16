"""Turning the app's (Ollama-style) conversation into each provider's format."""

import json


def args_dict(arguments) -> dict:
    if isinstance(arguments, dict):
        return arguments
    try:
        return json.loads(arguments or "{}")
    except ValueError:
        return {}


def tidy(messages: list[dict]) -> list[dict]:
    """Repair the history before a provider sees it: every tool call has its result and every result its call, it starts
    with a user turn, and neighbouring turns of the same role are joined. Cutting the history to its last N messages or
    interrupting a tool call would otherwise leave something the provider rejects on every later turn."""
    kept, i = [], 0
    while i < len(messages):
        m = messages[i]
        if m["role"] == "assistant" and m.get("tool_calls"):
            j = i + 1
            while j < len(messages) and messages[j]["role"] == "tool":
                j += 1
            results = messages[i + 1 : j]
            if len(results) >= len(m["tool_calls"]):
                kept += [m, *results[: len(m["tool_calls"])]]
            elif m.get("content"):
                kept.append({"role": "assistant", "content": m["content"]})
            i = j
            continue
        if m["role"] != "tool":
            kept.append(m)
        i += 1
    out, started = [], False
    for m in kept:
        started = started or m["role"] in ("system", "user")
        if not started:
            continue
        previous = out[-1] if out else None
        joinable = m["role"] in ("user", "assistant") and not m.get("tool_calls")
        if previous and previous["role"] == m["role"] and joinable and not previous.get("tool_calls"):
            out[-1] = {**previous, "content": f"{previous['content']}\n{m['content']}"}
        else:
            out.append(m)
    return out


def to_openai(messages: list[dict]) -> list[dict]:
    out, pending, n = [], [], 0
    for m in messages:
        if m["role"] == "assistant" and m.get("tool_calls"):
            calls = []
            for c in m["tool_calls"]:
                n += 1
                pending.append(f"call_{n}")
                function = {"name": c["function"]["name"], "arguments": json.dumps(args_dict(c["function"].get("arguments")))}
                calls.append({"id": pending[-1], "type": "function", "function": function})
            out.append({"role": "assistant", "content": m.get("content") or None, "tool_calls": calls})
        elif m["role"] == "tool":
            out.append({"role": "tool", "tool_call_id": pending.pop(0) if pending else "call_0", "content": m["content"]})
        else:
            out.append({"role": m["role"], "content": m["content"]})
    return out


def split_system(messages: list[dict]) -> tuple[str, list[dict]]:
    system = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    return system, [m for m in messages if m["role"] != "system"]


def to_anthropic(messages: list[dict]) -> tuple[str, list[dict]]:
    system, rest = split_system(messages)
    out, pending, n = [], [], 0
    for m in rest:
        if m["role"] == "assistant":
            blocks = [{"type": "text", "text": m["content"]}] if m.get("content") else []
            for c in m.get("tool_calls") or []:
                n += 1
                pending.append(f"toolu_{n}")
                blocks.append(
                    {
                        "type": "tool_use",
                        "id": pending[-1],
                        "name": c["function"]["name"],
                        "input": args_dict(c["function"].get("arguments")),
                    }
                )
            if blocks:
                out.append({"role": "assistant", "content": blocks})
        elif m["role"] == "tool":
            result = {"type": "tool_result", "tool_use_id": pending.pop(0) if pending else "toolu_0", "content": m["content"]}
            if out and out[-1]["role"] == "user" and isinstance(out[-1]["content"], list):
                out[-1]["content"].append(result)
            else:
                out.append({"role": "user", "content": [result]})
        else:
            out.append({"role": "user", "content": m["content"]})
    return system, out


def to_bedrock(messages: list[dict]) -> tuple[list[dict], list[dict]]:
    system, rest = split_system(messages)
    out, pending, n = [], [], 0
    for m in rest:
        if m["role"] == "assistant":
            blocks = [{"text": m["content"]}] if m.get("content") else []
            for c in m.get("tool_calls") or []:
                n += 1
                pending.append(f"tool_{n}")
                use = {"toolUseId": pending[-1], "name": c["function"]["name"], "input": args_dict(c["function"].get("arguments"))}
                blocks.append({"toolUse": use})
            if blocks:
                out.append({"role": "assistant", "content": blocks})
        elif m["role"] == "tool":
            result = {"toolResult": {"toolUseId": pending.pop(0) if pending else "tool_0", "content": [{"text": m["content"]}]}}
            if out and out[-1]["role"] == "user" and "toolResult" in out[-1]["content"][0]:
                out[-1]["content"].append(result)
            else:
                out.append({"role": "user", "content": [result]})
        else:
            out.append({"role": "user", "content": [{"text": m["content"]}]})
    return ([{"text": system}] if system else []), out
