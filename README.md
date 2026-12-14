# MCP Agent Tools

[![tests](https://github.com/abdis-lab/mcp-agent-tools/actions/workflows/tests.yml/badge.svg)](https://github.com/abdis-lab/mcp-agent-tools/actions/workflows/tests.yml)

AD331 Week 5 hands-on assignment. A **FastMCP server** (official MCP Python SDK) exposes three
tools over stdio. A **client** discovers them through the protocol, turns them into OpenAI
function-calling schemas, and runs a multi-turn agent loop with a hard `max_turns` limit.

| Tool | What it does | Safety |
|---|---|---|
| `query_database(sql)` | One SELECT on `data/enterprise_ops.db` (customers, products, inventory, orders) | sqlglot AST check (single SELECT, no DDL/DML/PRAGMA/ATTACH) **and** read-only connection (`mode=ro` + `PRAGMA query_only`) |
| `get_current_weather(city)` | Current weather from Open-Meteo (no key) | Async httpx with 5s timeout, clean error on timeout or bad response |
| `calculate(expression)` | Arithmetic and a few math functions | Walks the Python AST. No `eval()` or `exec()`, exponent and size limits |

## Architecture

```mermaid
sequenceDiagram
    participant U as User (Streamlit)
    participant L as Agent loop
    participant M as OpenAI model
    participant C as MCP client
    participant S as FastMCP server (stdio)
    C->>S: initialize + tools/list
    S-->>C: 3 tool schemas
    U->>L: question
    loop until answer or max_turns
        L->>M: messages + tools
        M-->>L: tool_calls (id, name, JSON args)
        L->>C: call_tool(name, args) for each call
        C->>S: tools/call
        S-->>C: result or isError text
        L->>L: append role=tool with the same tool_call_id
    end
    M-->>L: final answer
    L-->>U: answer + tool trace
```

```
mcp-agent-tools/
├── data/seed_db.py, enterprise_ops.db   # 8 customers, 8 products, 8 inventory rows, 12 orders
├── src/server/mcp_server.py             # FastMCP server, 3 tools
├── src/server/tools/                    # sql_tool.py, weather_tool.py, math_tool.py
├── src/client/mcp_client.py             # stdio transport, discovery, tool calls
├── src/client/agent_loop.py             # function-calling loop with max_turns
├── src/app.py                           # Streamlit chat UI with tool trace
└── tests/                               # 34 tests: tools, MCP client-server, agent loop, security
```

## Setup and run

Python 3.11+.

```bash
uv sync                      # or: pip install -r requirements.txt
cp .env.example .env         # add OPENAI_API_KEY (Open-Meteo needs no key)
python data/seed_db.py       # rebuilds the sample database (already committed)
streamlit run src/app.py     # chat UI
python -m src.server.mcp_server   # run the server alone (stdio)
mcp dev src/server/mcp_server.py  # optional: MCP Inspector
pytest -v                    # tests start the real server over stdio; no API key needed
```

## Security notes

- Stacked queries, DDL and DML are rejected by the AST check, and the connection itself is read-only.
- Tool errors go back to the model as text with `isError`, so the loop keeps going. Unexpected
  exceptions become a generic message. Full detail only goes to the server's stderr log, never
  to the client, and database errors have the file path removed.
- The math tool rejects names, attributes, lambdas and calls other than a short allow-list.

## AI use and audit

The code was written with Claude (AI). See [`ai_prompt_log.md`](ai_prompt_log.md).

## Status

- 34 tests pass locally and in GitHub Actions, including real MCP client-server calls over stdio.
- The agent loop is tested with a scripted model. It has not been run against the live OpenAI API yet.
- No video walkthrough is included.
