import sqlite3

import pytest

from src.server.tools.math_tool import MathToolError, calculate
from src.server.tools.sql_tool import DEFAULT_DB, SQLToolError, run_query, validate_select


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM customers; DROP TABLE customers",          # stacked query
        "SELECT 1; DELETE FROM orders",
        "DROP TABLE customers",                                    # DDL
        "CREATE TABLE x (id INT)",
        "ALTER TABLE customers ADD COLUMN pwned TEXT",
        "DELETE FROM orders WHERE 1=1",                            # DML
        "UPDATE products SET unit_price = 0",
        "INSERT INTO customers (name) VALUES ('evil')",
        "PRAGMA writable_schema = ON",
        "ATTACH DATABASE '/tmp/x.db' AS x",
        "SELECT name FROM customers WHERE name = '' OR 1=1; DROP TABLE orders; --'",  # classic injection
    ],
)
def test_sql_writes_and_stacked_queries_rejected(sql):
    with pytest.raises(SQLToolError):
        validate_select(sql)


async def test_database_is_read_only_even_if_validation_is_skipped():
    con = sqlite3.connect(f"file:{DEFAULT_DB.as_posix()}?mode=ro", uri=True)
    with pytest.raises(sqlite3.OperationalError):
        con.execute("DELETE FROM orders")
    con.close()
    out = await run_query("SELECT COUNT(*) FROM orders")
    assert out["rows"][0][0] == 12  # nothing was deleted


async def test_sql_errors_do_not_leak_paths_or_traces():
    with pytest.raises(SQLToolError) as info:
        await run_query("SELECT nope FROM customers")
    msg = str(info.value)
    assert "no such column" in msg
    assert str(DEFAULT_DB) not in msg and "Traceback" not in msg


@pytest.mark.parametrize(
    "expr",
    [
        "__import__('os').system('ls')",
        "().__class__.__bases__[0].__subclasses__()",
        "open('/etc/passwd').read()",
        "exec('print(1)')",
        "lambda: 1",
        "x + 1",
        "9 ** 99999",  # CPU / memory bomb
    ],
)
def test_math_blocks_code_execution(expr):
    with pytest.raises(MathToolError):
        calculate(expr)


def test_math_tool_never_uses_eval_or_exec():
    import ast
    import inspect

    import src.server.tools.math_tool as m

    tree = ast.parse(inspect.getsource(m))
    called = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "eval" not in called and "exec" not in called and "compile" not in called
