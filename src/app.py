"""Streamlit chat UI for the MCP agent. Shows discovered tools and every tool call.

Run:  streamlit run src/app.py   (needs OPENAI_API_KEY in .env)
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.client.agent_loop import run_agent  # noqa: E402
from src.client.mcp_client import MCPToolClient  # noqa: E402

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

st.set_page_config(page_title="MCP Agent Tools", page_icon="🛠️", layout="wide")
st.title("🛠️ MCP Agent Tools")
st.caption("An OpenAI function-calling agent using tools discovered from a local MCP server over stdio.")


async def discover() -> list[dict]:
    async with MCPToolClient() as client:
        return await client.openai_tools()


async def ask(question: str, model: str, max_turns: int, history: list[dict]):
    from openai import AsyncOpenAI

    llm = AsyncOpenAI()
    async with MCPToolClient() as client:
        return await run_agent(question, llm, client, model=model, max_turns=max_turns, history=history)


with st.sidebar:
    model = st.selectbox("Model", ["gpt-4o-mini", "gpt-4o"])
    max_turns = st.slider("Max turns (cycle bound)", 1, 10, 6)
    st.subheader("Tools discovered over MCP")
    try:
        for t in asyncio.run(discover()):
            with st.expander(t["function"]["name"]):
                st.write(t["function"]["description"])
                st.json(t["function"]["parameters"])
    except Exception:
        st.error("Could not start the MCP server. Run `python -m src.server.mcp_server` to see why.")
    if st.button("Clear chat"):
        st.session_state.chat = []

st.session_state.setdefault("chat", [])
for turn in st.session_state.chat:
    with st.chat_message(turn["role"]):
        st.markdown(turn["content"])

examples = "e.g. Which product made the most revenue, and what is that times 1.1? / What's the weather in Seattle?"
if question := st.chat_input(examples):
    st.session_state.chat.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        if not os.environ.get("OPENAI_API_KEY"):
            st.error("OPENAI_API_KEY is not set. Copy .env.example to .env and add your key.")
        else:
            history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.chat[:-1]]
            try:
                with st.spinner("Thinking and calling tools..."):
                    result = asyncio.run(ask(question, model, max_turns, history))
            except Exception as e:
                st.error(f"The agent failed: {type(e).__name__}. Check your API key and network.")
            else:
                for step in result.steps:
                    icon = "❌" if step.is_error else "✅"
                    with st.expander(f"{icon} Turn {step.turn}: {step.name} (id {step.tool_call_id})"):
                        st.code(json.dumps(step.arguments, indent=2) if isinstance(step.arguments, dict) else str(step.arguments))
                        st.code(step.output)
                st.markdown(result.answer)
                if result.stop_reason == "max_turns":
                    st.warning(f"Stopped at the {max_turns}-turn limit.")
                st.session_state.chat.append({"role": "assistant", "content": result.answer})
