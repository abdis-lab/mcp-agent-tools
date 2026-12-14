# AI Prompt and Audit Log

- **Assistant used:** Claude (Anthropic), in an agentic coding session
- **What it wrote:** the server, the three tools, the client, the agent loop, the UI, the tests and the docs
- **Honest note:** the code was generated in one session and checked against the brief while it
  was written. No separate first draft was saved, so this log does not have a before-and-after
  diff of an earlier AI draft. The one real bug found while running the tests is described below.

## 1. Prompt

The assignment's sample prompt, used as given: build a FastMCP server with a read-only SQLite
tool (AST validation), an async Open-Meteo weather tool and a safe AST math evaluator; an MCP
client over stdio that discovers tools and converts them to OpenAI tool schemas; and a
function-calling loop with `max_turns`, correct `tool_call_id` handling, and tests for tool
execution, discovery, chained calls, SQL rejection and code-execution blocking.

## 2. Problems found while building and testing

| # | What happened | Cause | Fix |
|---|---|---|---|
| 1 | On the first test run, every client-server test failed with "Connection closed" | The newest `mcp` package is version 2, where `mcp.server.fastmcp` no longer exists, so the server crashed on import | Pinned `mcp[cli]>=1.2,<2` in `pyproject.toml` and `requirements.txt`, matching the FastMCP API the brief uses |
| 2 | Caught in review before the first run: the SQL tool's description was written as an f-string, which Python does not treat as a docstring, so discovery would have shown an empty description | f-string used as a docstring | Passed it with `@mcp.tool(description=...)`; `test_tools_are_discovered_over_stdio` checks the description |
| 3 | Caught in review: opening the MCP session in a pytest fixture can close it from a different task, which anyio does not allow | Fixture setup and teardown can run in different tasks | Each test opens the client with `async with` inside the test |

## 3. Check against the brief's security points

| Risk | How it is handled | Test |
|---|---|---|
| SQL injection / stacked queries | sqlglot must parse exactly one statement, and it must be a SELECT | `test_sql_writes_and_stacked_queries_rejected` |
| DDL/DML destroying data | AST walk rejects Drop/Create/Alter/Insert/Update/Delete/Pragma/Attach; DB opened `mode=ro` with `query_only` | `test_database_is_read_only_even_if_validation_is_skipped` |
| Arbitrary code execution in math | AST allow-list, no `eval`/`exec`/`compile`, exponent cap | `test_math_blocks_code_execution`, `test_math_tool_never_uses_eval_or_exec` |
| Leaking traces or DB paths | Safe error types pass through; anything else becomes a generic message; path removed from SQLite errors | `test_sql_errors_do_not_leak_paths_or_traces` |
| Endless tool loops | Hard `max_turns` | `test_max_turns_stops_a_looping_model` |
| tool_call_id mismatches | One tool message per call id, right after the assistant message with those calls | `test_chained_sql_then_math_loop`, `test_parallel_tool_calls_in_one_turn` |

## 4. What was not verified

- The agent has not been run against the live OpenAI API.
- The live Open-Meteo call was not made from the build machine (no network). The tests use a mock transport.
