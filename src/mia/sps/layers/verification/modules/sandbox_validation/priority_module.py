"""Interpreter for one intentionally small, pure Python expression capability.

The candidate is data, never imported, compiled to bytecode, or executed as
Python. Only exact primitive inputs and a checked, bounded expression tree enter
the interpreter. Calls, attributes, indexing, loops and imports are not supported.
"""

import ast
import operator
import io
import tokenize

OUTPUTS = ("due", "scheduled", "undated", "completed")
NAMES = frozenset({"due", "done", "now"})
MAX_SOURCE = 2048
_COMPARISONS = {
    ast.Eq: operator.eq,
    ast.NotEq: operator.ne,
    ast.Lt: operator.lt,
    ast.LtE: operator.le,
    ast.Gt: operator.gt,
    ast.GtE: operator.ge,
}


def _validate(node):
    if isinstance(node, ast.Name) and node.id in NAMES:
        return
    if isinstance(node, ast.Constant) and (
        type(node.value) is bool or
        (type(node.value) is str and node.value in (*OUTPUTS, ""))
    ):
        return
    if isinstance(node, ast.IfExp):
        for child in (node.test, node.body, node.orelse):
            _validate(child)
        return
    if isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in _COMPARISONS:
        _validate(node.left)
        _validate(node.comparators[0])
        return
    if isinstance(node, ast.BoolOp) and type(node.op) in (ast.And, ast.Or):
        for child in node.values:
            _validate(child)
        return
    if isinstance(node, ast.UnaryOp) and type(node.op) is ast.Not:
        _validate(node.operand)
        return
    raise ValueError("Candidate expression exceeds the restricted priority contract.")


def _evaluate(node, inputs):
    if isinstance(node, ast.Name):
        return inputs[node.id]
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.IfExp):
        branch = node.body if _evaluate(node.test, inputs) else node.orelse
        return _evaluate(branch, inputs)
    if isinstance(node, ast.Compare):
        return _COMPARISONS[type(node.ops[0])](
            _evaluate(node.left, inputs), _evaluate(node.comparators[0], inputs)
        )
    if isinstance(node, ast.BoolOp):
        values = (_evaluate(child, inputs) for child in node.values)
        return all(values) if isinstance(node.op, ast.And) else any(values)
    if isinstance(node, ast.UnaryOp):
        return not _evaluate(node.operand, inputs)
    raise ValueError("Unsupported expression.")


class PriorityModule:
    def __init__(self, source):
        if type(source) is not str or not source.strip() or len(source.encode()) > MAX_SOURCE:
            raise ValueError("Candidate must be a bounded Python priority module.")
        try:
            if any(token.type == tokenize.COMMENT for token in tokenize.generate_tokens(io.StringIO(source).readline)):
                raise ValueError("Comments are outside the candidate contract.")
            tree = ast.parse(source)
        except (SyntaxError, RecursionError, ValueError, tokenize.TokenError):
            raise ValueError("Candidate is not valid restricted Python.") from None
        if len(list(ast.walk(tree))) > 100 or len(tree.body) != 1:
            raise ValueError("Candidate is outside the bounded expression scope.")
        function = tree.body[0]
        if not isinstance(function, ast.FunctionDef):
            raise ValueError("Supply exactly one priority function.")
        args = function.args
        if (
            function.name != "priority" or function.decorator_list or function.returns
            or getattr(function, "type_params", []) or args.posonlyargs or args.kwonlyargs
            or args.vararg or args.kwarg or args.defaults or args.kw_defaults
            or [arg.arg for arg in args.args] != ["due", "done", "now"]
            or any(arg.annotation for arg in args.args)
            or len(function.body) != 1 or not isinstance(function.body[0], ast.Return)
        ):
            raise ValueError("Expected def priority(due, done, now): followed by a single return.")
        self.expression = function.body[0].value
        _validate(self.expression)

    def classify(self, due, done, now):
        if (
            type(due) is not str or type(now) is not str or type(done) is not bool
            or len(due) > 16 or len(now) != 16
        ):
            raise ValueError("Invalid priority input.")
        try:
            output = _evaluate(self.expression, {"due": due, "done": done, "now": now})
        except (TypeError, ValueError):
            raise ValueError("Candidate expression cannot classify the supplied task.") from None
        if type(output) is not str or output not in OUTPUTS:
            raise ValueError("Candidate output is outside the priority contract.")
        return output

