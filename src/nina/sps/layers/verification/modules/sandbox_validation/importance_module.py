"""Versioned extension of the restricted priority module, not host Python."""

import ast
import io
import tokenize

from .priority_module import MAX_SOURCE, PriorityModule


def _importance_value(node, important):
    if isinstance(node, ast.Name) and node.id == "important":
        return important
    if isinstance(node, ast.Constant) and (
        type(node.value) is bool or node.value in ("high", "normal")
    ):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return not _importance_value(node.operand, important)
    if isinstance(node, ast.IfExp):
        # Check both branches, including the branch that is not selected.
        test = _importance_value(node.test, important)
        yes = _importance_value(node.body, important)
        no = _importance_value(node.orelse, important)
        return yes if test else no
    raise ValueError("Importance expression is outside the restricted contract.")


class ImportanceModule:
    """Exact two-function module; the v1 classifier remains unchanged in contract."""

    def __init__(self, source):
        if type(source) is not str or len(source.encode()) > MAX_SOURCE:
            raise ValueError("Candidate is too large.")
        try:
            if any(t.type == tokenize.COMMENT for t in tokenize.generate_tokens(io.StringIO(source).readline)):
                raise ValueError("Comments are outside the candidate contract.")
            tree = ast.parse(source)
        except (SyntaxError, RecursionError, ValueError, tokenize.TokenError):
            raise ValueError("Invalid restricted module.") from None
        if len(list(ast.walk(tree))) > 130 or len(tree.body) != 2:
            raise ValueError("Expected two bounded functions.")
        self.priority_source = ast.unparse(tree.body[0])
        self.priority = PriorityModule(self.priority_source)
        function = tree.body[1]
        if not isinstance(function, ast.FunctionDef):
            raise ValueError("Expected importance function.")
        args = function.args
        if (
            function.name != "importance" or function.decorator_list or function.returns
            or getattr(function, "type_params", []) or args.posonlyargs or args.kwonlyargs
            or args.vararg or args.kwarg or args.defaults or args.kw_defaults
            or [arg.arg for arg in args.args] != ["important"]
            or any(arg.annotation for arg in args.args)
            or len(function.body) != 1 or not isinstance(function.body[0], ast.Return)
        ):
            raise ValueError("Expected def importance(important): followed by a single return.")
        self.expression = function.body[0].value
        self.importance(False)
        self.importance(True)

    def classify(self, due, done, now):
        return self.priority.classify(due, done, now)

    def importance(self, important):
        if type(important) is not bool:
            raise ValueError("Importance input must be boolean.")
        result = _importance_value(self.expression, important)
        if type(result) is not str or result not in ("high", "normal"):
            raise ValueError("Importance output must be high or normal.")
        return result
