"""MCP client: starts the server over stdio, discovers its tools and calls them."""

from __future__ import annotations

import sys
from contextlib import AsyncExitStack
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]


class MCPToolClient:
    """Async context manager. Tools are discovered from the server, never hard-coded."""

    def __init__(self, command: str | None = None, args: list[str] | None = None):
        self.params = StdioServerParameters(
            command=command or sys.executable,
            args=args or ["-m", "src.server.mcp_server"],
            cwd=str(ROOT),
        )
        self.session: ClientSession | None = None
        self._stack: AsyncExitStack | None = None
        self._tools = None

    async def __aenter__(self) -> "MCPToolClient":
        self._stack = AsyncExitStack()
        read, write = await self._stack.enter_async_context(stdio_client(self.params))
        self.session = await self._stack.enter_async_context(ClientSession(read, write))
        await self.session.initialize()
        return self

    async def __aexit__(self, *exc) -> None:
        if self._stack is not None:
            await self._stack.aclose()

    async def list_tools(self):
        if self._tools is None:
            self._tools = (await self.session.list_tools()).tools
        return self._tools

    async def openai_tools(self) -> list[dict]:
        """Convert MCP tool definitions into OpenAI function-calling schemas."""
        return [
            {
                "type": "function",
                "function": {
                    "name": t.name,
                    "description": (t.description or "").strip(),
                    "parameters": t.inputSchema or {"type": "object", "properties": {}},
                },
            }
            for t in await self.list_tools()
        ]

    async def tool_names(self) -> set[str]:
        return {t.name for t in await self.list_tools()}

    async def call_tool(self, name: str, arguments: dict) -> tuple[str, bool]:
        """Return (text, is_error). Errors come back as text so the model can recover."""
        result = await self.session.call_tool(name, arguments)
        text = "\n".join(c.text for c in result.content if getattr(c, "type", "") == "text")
        return text or "(no output)", bool(result.isError)
