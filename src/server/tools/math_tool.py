"""Safe math evaluator. Walks the Python AST and only allows numbers, arithmetic and a few
named functions. eval() and exec() are never used."""

from __future__ import annotations

import ast
import math
import operator

_BIN = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod, ast.Pow: operator.pow,
}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}
_FUNCS = {
    "sqrt": math.sqrt, "abs": abs, "round": round, "min": min, "max": max,
    "log": math.log, "log10": math.log10, "exp": math.exp, "floor": math.floor, "ceil": math.ceil,
}
_CONSTS = {"pi": math.pi, "e": math.e}
MAX_LEN = 200
MAX_EXPONENT = 1000
MAX_ABS = 1e100


class MathToolError(ValueError):
    pass


def _eval(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.Name) and node.id in _CONSTS:
        return _CONSTS[node.id]
    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
        return _UNARY[type(node.op)](_eval(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _BIN:
        left, right = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > MAX_EXPONENT:
            raise MathToolError("Exponent is too large.")
        result = _BIN[type(node.op)](left, right)
        if isinstance(result, (int, float)) and abs(result) > MAX_ABS:
            raise MathToolError("Result is too large.")
        return result
    if (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in _FUNCS
        and not node.keywords
    ):
        return _FUNCS[node.func.id](*[_eval(a) for a in node.args])
    raise MathToolError(f"'{type(node).__name__}' is not allowed in a math expression.")


def calculate(expression: str) -> dict:
    if not expression or len(expression) > MAX_LEN:
        raise MathToolError(f"Expression must be 1-{MAX_LEN} characters.")
    try:
        tree = ast.parse(expression.strip(), mode="eval")
    except SyntaxError:
        raise MathToolError("Expression is not valid math.") from None
    try:
        value = _eval(tree)
    except ZeroDivisionError:
        raise MathToolError("Division by zero.") from None
    except (OverflowError, ValueError, TypeError) as e:
        if isinstance(e, MathToolError):
            raise
        raise MathToolError(f"Could not calculate: {e}") from None
    if isinstance(value, float):
        value = round(value, 10)
    return {"expression": expression.strip(), "result": value}
