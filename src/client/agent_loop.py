"""Multi-turn function-calling loop: the model asks for tools, the client runs them over MCP,
results go back with the matching tool_call_id, and the loop stops at max_turns."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

SYSTEM_PROMPT = (
    "You are an operations assistant for a small electronics company. Use the tools to answer: "
    "query_database for orders, customers, products and inventory; get_current_weather for weather; "
    "calculate for any arithmetic. Never guess numbers you can look up or calculate. "
    "If a tool returns an error, fix the call or explain the problem. Keep answers short."
)
MAX_TOOL_OUTPUT = 4000


@dataclass
class ToolStep:
    turn: int
    tool_call_id: str
    name: str
    arguments: Any
    output: str
    is_error: bool


@dataclass
class AgentResult:
    answer: str
    stop_reason: str  # "answered" | "max_turns"
    turns: int
    steps: list[ToolStep] = field(default_factory=list)
    messages: list[dict] = field(default_factory=list)


async def run_agent(
    question: str,
    llm: Any,
    tools_client: Any,
    model: str = "gpt-4o-mini",
    max_turns: int = 6,
    history: list[dict] | None = None,
) -> AgentResult:
    tools = await tools_client.openai_tools()
    known = await tools_client.tool_names()
    messages: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}, *(history or [])]
    messages.append({"role": "user", "content": question})
    steps: list[ToolStep] = []

    for turn in range(1, max_turns + 1):
        response = await llm.chat.completions.create(
            model=model, messages=messages, tools=tools, tool_choice="auto", temperature=0
        )
        msg = response.choices[0].message
        calls = list(msg.tool_calls or [])
        if not calls:
            messages.append({"role": "assistant", "content": msg.content or ""})
            return AgentResult(msg.content or "", "answered", turn, steps, messages)

        # The assistant message with tool_calls must come before the tool results.
        messages.append(
            {
                "role": "assistant",
                "content": msg.content,
                "tool_calls": [
                    {"id": c.id, "type": "function", "function": {"name": c.function.name, "arguments": c.function.arguments}}
                    for c in calls
                ],
            }
        )
        for call in calls:
            name = call.function.name
            try:
                args = json.loads(call.function.arguments or "{}")
                if not isinstance(args, dict):
                    raise ValueError
            except (json.JSONDecodeError, ValueError):
                output, is_error, args = "Error: tool arguments must be a JSON object.", True, call.function.arguments
            else:
                if name not in known:
                    output, is_error = f"Error: unknown tool '{name}'.", True
                else:
                    output, is_error = await tools_client.call_tool(name, args)
            output = output[:MAX_TOOL_OUTPUT]
            steps.append(ToolStep(turn, call.id, name, args, output, is_error))
            # Every tool_call_id gets exactly one tool message, in order.
            messages.append({"role": "tool", "tool_call_id": call.id, "content": output})

    return AgentResult(
        f"I stopped after {max_turns} steps without a final answer. Try a more specific question.",
        "max_turns",
        max_turns,
        steps,
        messages,
    )
