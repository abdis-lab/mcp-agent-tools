"""FastMCP server exposing three tools over stdio: SQL (read-only), weather and math.

Run directly:   python -m src.server.mcp_server
Inspect:        mcp dev src/server/mcp_server.py
"""

from __future__ import annotations

import logging

from mcp.server.fastmcp import FastMCP

from .tools.math_tool import MathToolError, calculate as _calculate
from .tools.sql_tool import SCHEMA_HINT, SQLToolError, run_query
from .tools.weather_tool import WeatherToolError, get_weather

logging.basicConfig(level=logging.WARNING)  # stdout is the MCP channel; logs go to stderr
log = logging.getLogger("mcp_server")

mcp = FastMCP("enterprise-ops")

_SAFE_ERRORS = (SQLToolError, MathToolError, WeatherToolError)


def _safe(exc: Exception, tool: str) -> ValueError:
    """Known tool errors pass through. Anything else becomes a generic message (no traces, no paths)."""
    if isinstance(exc, _SAFE_ERRORS):
        return ValueError(str(exc))
    log.exception("unexpected failure in %s", tool)  # full detail only in the server's stderr
    return ValueError(f"{tool} failed unexpectedly. Try a different request.")


SQL_DESCRIPTION = (
    "Run ONE read-only SQLite SELECT against the company operations database and return columns "
    "and rows (max 100). Writes, DDL, PRAGMA and multiple statements are rejected. " + SCHEMA_HINT
)


@mcp.tool(description=SQL_DESCRIPTION)
async def query_database(sql: str) -> dict:
    try:
        return await run_query(sql)
    except Exception as e:
        raise _safe(e, "query_database") from None


@mcp.tool()
async def get_current_weather(city: str) -> dict:
    """Get the current temperature (C), wind speed (km/h) and conditions for a city, from Open-Meteo."""
    try:
        return await get_weather(city)
    except Exception as e:
        raise _safe(e, "get_current_weather") from None


@mcp.tool()
def calculate(expression: str) -> dict:
    """Evaluate an arithmetic expression safely, e.g. '(279.5 * 2) * 1.1' or 'sqrt(144) + 3'.
    Supports + - * / // % **, parentheses, pi, e and sqrt, abs, round, min, max, log, log10, exp, floor, ceil."""
    try:
        return _calculate(expression)
    except Exception as e:
        raise _safe(e, "calculate") from None


if __name__ == "__main__":
    mcp.run()  # stdio transport
