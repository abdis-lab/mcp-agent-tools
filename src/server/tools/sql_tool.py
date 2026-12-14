"""Read-only SQL tool. Two independent layers:

1. AST validation with sqlglot: exactly one statement, and it must be a plain SELECT
   (or a UNION / CTE of SELECTs) with no write, DDL, PRAGMA or ATTACH nodes anywhere.
2. The database is opened read-only (mode=ro URI + PRAGMA query_only), so even a query that
   somehow slipped past layer 1 cannot change data.
"""

from __future__ import annotations

import asyncio
import os
import sqlite3
from pathlib import Path

import sqlglot
from sqlglot import exp

DEFAULT_DB = Path(__file__).resolve().parents[3] / "data" / "enterprise_ops.db"
MAX_ROWS = 100

_FORBIDDEN = tuple(
    getattr(exp, name)
    for name in (
        "Insert", "Update", "Delete", "Drop", "Create", "Alter", "Merge", "Command",
        "Pragma", "Attach", "Detach", "Transaction", "Commit", "Rollback", "Into",
    )
    if hasattr(exp, name)
)


class SQLToolError(ValueError):
    """Safe, user-facing error. Never contains file paths or stack traces."""


def db_path() -> Path:
    return Path(os.environ.get("ENTERPRISE_DB", DEFAULT_DB))


def validate_select(query: str) -> str:
    if not query or not query.strip():
        raise SQLToolError("Query is empty.")
    if len(query) > 2000:
        raise SQLToolError("Query is too long.")
    try:
        statements = [s for s in sqlglot.parse(query, read="sqlite") if s is not None]
    except sqlglot.errors.ParseError:
        raise SQLToolError("Query could not be parsed as SQL.") from None
    if len(statements) != 1:
        raise SQLToolError("Only one statement is allowed (stacked queries are blocked).")
    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        raise SQLToolError("Only SELECT queries are allowed.")
    for node in tree.walk():
        if isinstance(node, _FORBIDDEN):
            raise SQLToolError(f"{type(node).__name__} is not allowed. This tool is read-only.")
    return query.strip().rstrip(";")


def _execute(query: str, path: Path, max_rows: int) -> dict:
    if not path.exists():
        raise SQLToolError("The database is not available.")
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=5)
    try:
        con.execute("PRAGMA query_only = ON")
        cur = con.execute(query)
        rows = cur.fetchmany(max_rows + 1)
        columns = [d[0] for d in cur.description or []]
    except sqlite3.Error as e:
        # Keep the SQLite reason (e.g. "no such column: x") but never the file path.
        raise SQLToolError(f"Database error: {str(e).replace(str(path), '<db>')}") from None
    finally:
        con.close()
    return {
        "columns": columns,
        "rows": [list(r) for r in rows[:max_rows]],
        "row_count": min(len(rows), max_rows),
        "truncated": len(rows) > max_rows,
    }


async def run_query(query: str, path: Path | None = None, max_rows: int = MAX_ROWS) -> dict:
    safe = validate_select(query)
    # sqlite3 is blocking, so run it in a worker thread to keep the event loop free.
    return await asyncio.to_thread(_execute, safe, path or db_path(), max_rows)


SCHEMA_HINT = (
    "Tables: customers(id, name, email, city, signup_date); products(id, name, category, unit_price); "
    "inventory(product_id, quantity, warehouse); orders(id, customer_id, product_id, quantity, order_date, status)."
)
