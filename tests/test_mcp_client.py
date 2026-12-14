"""Client-server tests over the real stdio transport, plus the agent loop with a scripted model."""

import json
from types import SimpleNamespace as NS

import pytest

from src.client.agent_loop import run_agent
from src.client.mcp_client import MCPToolClient


def _call(cid, name, args):
    return NS(id=cid, type="function", function=NS(name=name, arguments=json.dumps(args)))


class ScriptedLLM:
    """Plays back assistant messages in order and records what it was sent."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.sent = []
        self.chat = NS(completions=NS(create=self._create))

    async def _create(self, **kwargs):
        self.sent.append(json.loads(json.dumps(kwargs["messages"], default=str)))
        reply = self.replies.pop(0) if self.replies else self.replies_last
        self.replies_last = reply
        return NS(choices=[NS(message=reply)])


async def test_tools_are_discovered_over_stdio():
    async with MCPToolClient() as mcp_client:
        tools = await mcp_client.openai_tools()
        names = {t["function"]["name"] for t in tools}
        assert names == {"query_database", "get_current_weather", "calculate"}
        sql = next(t for t in tools if t["function"]["name"] == "query_database")["function"]
        assert sql["parameters"]["properties"]["sql"]["type"] == "string"
        assert "read-only" in sql["description"]


async def test_call_tool_over_mcp():
    async with MCPToolClient() as mcp_client:
        text, is_error = await mcp_client.call_tool("calculate", {"expression": "2 ** 10"})
        assert not is_error and "1024" in text


async def test_tool_error_comes_back_as_text_not_crash():
    async with MCPToolClient() as mcp_client:
        text, is_error = await mcp_client.call_tool("query_database", {"sql": "DROP TABLE customers"})
        assert is_error and ("read-only" in text.lower() or "only select" in text.lower())


async def test_chained_sql_then_math_loop():
    async with MCPToolClient() as mcp_client:
        llm = ScriptedLLM([
            NS(content=None, tool_calls=[_call("call_sql", "query_database", {"sql": "SELECT unit_price FROM products WHERE name = '27in Monitor'"})]),
            NS(content=None, tool_calls=[_call("call_math", "calculate", {"expression": "279.5 * 3"})]),
            NS(content="Three monitors cost $838.50.", tool_calls=None),
        ])
        result = await run_agent("What do 3 monitors cost?", llm, mcp_client)
        assert result.stop_reason == "answered" and result.turns == 3
        assert [s.name for s in result.steps] == ["query_database", "calculate"]
        assert "279.5" in result.steps[0].output and "838.5" in result.steps[1].output
        # tool_call_id reconciliation: each tool message answers the call right before it
        final_sent = llm.sent[-1]
        tool_msgs = [m for m in final_sent if m["role"] == "tool"]
        assert [m["tool_call_id"] for m in tool_msgs] == ["call_sql", "call_math"]
        for i, m in enumerate(final_sent):
            if m["role"] == "tool":
                prev_ids = [c["id"] for c in final_sent[i - 1].get("tool_calls") or []] or None
                assert prev_ids is None or m["tool_call_id"] in prev_ids


async def test_parallel_tool_calls_in_one_turn():
    async with MCPToolClient() as mcp_client:
        llm = ScriptedLLM([
            NS(content=None, tool_calls=[_call("a", "calculate", {"expression": "1+1"}), _call("b", "calculate", {"expression": "2+2"})]),
            NS(content="2 and 4", tool_calls=None),
        ])
        result = await run_agent("two sums", llm, mcp_client)
        assert [s.tool_call_id for s in result.steps] == ["a", "b"] and result.answer == "2 and 4"


async def test_max_turns_stops_a_looping_model():
    async with MCPToolClient() as mcp_client:
        looping = NS(content=None, tool_calls=[_call("again", "calculate", {"expression": "1+1"})])
        llm = ScriptedLLM([looping] * 20)
        result = await run_agent("loop forever", llm, mcp_client, max_turns=3)
        assert result.stop_reason == "max_turns" and len(result.steps) == 3


async def test_bad_json_arguments_are_reported_to_the_model():
    async with MCPToolClient() as mcp_client:
        bad = NS(id="x", type="function", function=NS(name="calculate", arguments="{not json"))
        llm = ScriptedLLM([NS(content=None, tool_calls=[bad]), NS(content="sorry", tool_calls=None)])
        result = await run_agent("q", llm, mcp_client)
        assert result.steps[0].is_error and "JSON" in result.steps[0].output
